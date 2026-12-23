"""
Does the running detector open the right incident for each fault, and close it? About 3 minutes, with live traffic:

    uv run -m checks.check_detect
"""
import json
import time
import faults
from checks.tools import check, compose


def events(since):
    lines = compose('logs', '--no-log-prefix', 'detector').splitlines()
    return [e for e in map(json.loads, (x for x in lines if x.startswith('{'))) if e['at'] >= since]


def wait_for(event, since, seconds):
    while time.time() < since + seconds:
        if found := [e for e in events(since) if e['event'] == event]:
            return found[0]
        time.sleep(1)


faults.off()
compose('up', '-d', '--wait', 'traffic', 'detector')
time.sleep(30)  # a full window of normal traffic
quiet = time.time()
time.sleep(20)
check('healthy shop: silence', events(quiet) == [], events(quiet))
for fault, expected in (('slow-database', '/customers/{customer_id}/orders slow'), ('payment-outage', '/orders failing'), ('bad-deploy', '/orders failing')):
    faults.FAULTS[fault]()
    broken = time.time()
    opened = wait_for('incident opened', broken, 45)
    check(f'{fault}: noticed, with the right symptom', opened and list(opened['symptoms']) == [expected],
          opened and f"after {opened['at'] - broken:.0f} s: {opened['symptoms']}")
    faults.off()
    healed = time.time()
    closed = wait_for('incident closed', healed, 60)
    check(f'{fault}: closed after healing', closed, closed and f"after {closed['at'] - healed:.0f} s")
