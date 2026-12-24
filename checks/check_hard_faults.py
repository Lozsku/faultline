"""
Is each harder fault noticed, does it leave a clue an investigator can find, and does it heal? About a minute each; start the shop first:

    uv run -m checks.check_hard_faults [fault ...]
"""
import sys
import time
import faults
from checks.tools import check
from detect import WINDOW, snapshot, symptoms
from tools import SPECS, Tools

CLUES = {  # (what customers notice, text that must be in one line of evidence)
    'slow-release': ('/customers/{customer_id}/orders slow', ['customer_id::text = %s::text ORDER BY created_at DESC LIMIT 20 | before: never happened']),
    'blocked-table': ('/orders failing', ['PoolTimeout']),
    'slow-bank': ('/orders slow', ['payments: POST /payments | before']),
    'restarting': ('/orders failing', ['Finished server process']),
    'bad-prices': ('/orders failing', ['integer out of range']),
    'wrong-address': ('/orders failing', ['Name or service not known', 'payments: running']),
    'read-only-db': ('/orders failing', ['read-only transaction']),
    'slow-payments': ('/orders slow', ['+    await asyncio.sleep(0.5)', 'payments: POST /payments | before']),
    'database-down': ('/products failing', ['db: exited']),
    'wrong-suspect': ('/orders failing', ['integer out of range', 'order %s is %s']),
    'innocent-log': ('/orders slow', ['the bank said', 'payments: POST /payments | before']),
    'innocent-page': ('/orders failing', ['read-only transaction', 'LIMIT 25']),
    'innocent-nearby': ('/orders failing', ['read-only transaction', '+        total = sum(line.quantity * prices']),
    'wrong-unit': ('/orders failing', ['integer out of range', '100_000']),
    'bad-log-line': ('/orders failing', ['IndexError', '+    log.info(']),
    'two-at-once': ('/orders failing', ['payments: exited', 'indexes: btree (id)']),
}


def hurting():
    now = time.time()
    return symptoms(snapshot(now), snapshot(now - WINDOW))


faults.off()
time.sleep(30)
for fault in sys.argv[1:] or CLUES:
    symptom, clues = CLUES[fault]
    faults.FAULTS[fault]()
    broken = time.time()
    while symptom not in (seen := hurting()) and time.time() < broken + 45:
        time.sleep(1)
    noticed = time.time()
    check(f'{fault}: noticed', symptom in seen, f'after {noticed - broken:.0f} s: {seen}')
    time.sleep(20)
    tools = Tools(noticed)
    said = '\n'.join(tools.answer(x, {}) for x in SPECS)
    check(f'{fault}: the clue is there', all(c in said for c in clues))
    if fault == 'blocked-table':
        waiting = next(x for x in tools.lines.values() if x.startswith('waiting for a lock'))
        check(f'{fault}: queries are waiting', int(waiting.split()[-1]) > 0, waiting)
    check(f'{fault}: nothing gives it away', not any(w in said.lower() for w in (*faults.FAULTS, 'faults.py', 'pg_sleep')))
    faults.off()
    time.sleep(28)
    check(f'{fault}: healed', hurting() == {})
