"""
How many customers must be hurt before the alarm rings? Tried on two recordings:
- checkpoint 4: healthy minutes and nine faults with exact times
- checkpoint 5: the evening with the real false alarm (metrics.json.gz, saved from Prometheus by `save`)

    PYTHONPATH=. uv run experiments/cp6-alarm/compare.py
"""
import gzip
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
import httpx
from bench.alerts import LEARN, load
from detect import CALM, EVERY, PROMETHEUS, SERIES, WINDOW, key, symptoms

SAVED = Path(__file__).parent / 'metrics.json.gz'
START, END, FALSE = 1798028840, 1798031210, 1798031138  # the evening of checkpoint 5, and its false alarm


def save():
    series = {}
    for at in range(START - 60, END, 2000):  # Prometheus gives at most 11,000 points per series
        r = httpx.get(f'{PROMETHEUS}/api/v1/query_range', timeout=60, params={'query': SERIES, 'start': at, 'end': min(at + 1999, END), 'step': 1}).json()
        for s in r['data']['result']:
            series.setdefault(json.dumps(s['metric'], sort_keys=True), []).extend(s['values'])
    SAVED.write_bytes(gzip.compress(json.dumps([(json.loads(k), v) for k, v in series.items()]).encode()))


def incidents(shots, start, end, hurt):
    """The detector's own rules, replayed: [(opened, closed)]"""
    found, calm = [], 0
    for t in range(int(start), int(end), EVERY):
        bad = symptoms(shots[t], shots[t - WINDOW], hurt)
        if bad and (not found or found[-1][1]):
            found.append([t, None])
        calm = 0 if bad else calm + 1
        if found and not found[-1][1] and calm == CALM:
            found[-1][1] = t
    return found


if __name__ == '__main__':
    if sys.argv[1:] == ['save']:
        save()
    run, shots = load()
    evening = defaultdict(dict)
    for labels, values in json.loads(gzip.decompress(SAVED.read_bytes())):
        for at, count in values:
            evening[int(at)][key(labels)] = float(count)
    base = None
    for hurt in range(1, 7):
        healthy = incidents(shots, run['start'] + LEARN, run['healthy_until'], hurt)
        noticed = defaultdict(list)
        for s in run['switched']:
            hits = [t for t in range(int(s['on']) + 1, int(s['off'])) if symptoms(shots[t], shots[t - WINDOW], hurt)]
            noticed[s['fault']].append(round(hits[0] - s['on'], 1) if hits else None)
        live = [o for o, _ in incidents(evening, START, END, hurt)]
        base = base or live
        print(f"at least {hurt}: recording 1: {len(healthy)} false, noticed after {dict(noticed)}")
        print(f"            evening: {len(live)} incidents at {[time.strftime('%H:%M:%S', time.localtime(t)) for t in live]}")
