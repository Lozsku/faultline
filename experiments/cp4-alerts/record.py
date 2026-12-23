"""
One long recording: 5 healthy minutes, then each fault 3 times (25 s broken, 30 s healed). 20 requests per second, about 14 minutes.
Every alert rule is then tried on the same recording, so they all face exactly the same shop.

    PYTHONPATH=. uv run experiments/cp4-alerts/record.py
"""
import gzip
import json
import subprocess
import time
from pathlib import Path
import httpx
import faults
from checks.tools import compose
from detect import PROMETHEUS, SERIES

FOLDER = Path(__file__).parent
RATE, HEALTHY, BROKEN, HEALED, REPEATS = 20, 300, 25, 30, 3

faults.off()
compose('up', '-d', '--wait')
compose('stop', 'traffic', 'detector')
seconds = 30 + HEALTHY + REPEATS * len(faults.FAULTS) * (BROKEN + HEALED + 6)  # switching takes a few seconds too
traffic = subprocess.Popen(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'traffic', 'python', '-m', 'bench.traffic',
                            'replay', str(RATE), str(seconds * RATE)], stdout=open(FOLDER / 'customers.json', 'w'))
time.sleep(30)  # fill the first window
start = time.time()
time.sleep(HEALTHY)
switched = []
for _ in range(REPEATS):
    for fault, switch in faults.FAULTS.items():
        begin = time.time()
        switch()
        on = time.time()
        time.sleep(BROKEN)
        off = time.time()
        faults.off()
        healed = time.time()
        switched.append({'fault': fault, 'begin': begin, 'on': on, 'off': off, 'healed': healed})
        print(fault, round(on - start), flush=True)
        time.sleep(HEALED)
end = time.time()
traffic.wait()

series = []
for at in range(int(start) - 70, int(end), 600):  # Prometheus gives at most 11,000 moments per question
    r = httpx.get(f'{PROMETHEUS}/api/v1/query_range', timeout=60, params={
        'query': SERIES, 'start': at, 'end': min(at + 599, int(end)), 'step': 1}).json()
    series += [[m['metric'], [[t, int(v)] for t, v in m['values']]] for m in r['data']['result']]
with gzip.open(FOLDER / 'metrics.json.gz', 'wt') as f:
    json.dump({'start': start, 'healthy_until': start + HEALTHY, 'end': end, 'switched': switched, 'series': series}, f)
print('done', len(series), 'series')
