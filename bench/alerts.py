"""
Tries alert rules on the recording: how fast do they notice each fault, and how often do they cry wolf?

    uv run -m bench.alerts          # writes experiments/cp4-alerts/scores.json and prints a table
"""
import gzip
import json
from collections import defaultdict
from detect import FAILING, compare, key, quantile

FOLDER = 'experiments/cp4-alerts'
WINDOWS = (10, 20, 30, 60)
SPEEDS = {'typical (median)': 0.5, 'slowest 5%': 0.95, 'slowest 1%': 0.99}
LEARN = 60  # the first healthy seconds teach each speed rule what normal is; its limit is twice that, plus 5 ms


def load():
    run = json.loads(gzip.open(f'{FOLDER}/metrics.json.gz').read())
    shots = defaultdict(dict)
    for labels, values in run['series']:
        for at, count in values:
            shots[int(at)][key(labels)] = count
    return run, shots


def looks(run, shots, window):
    """[(moment, comparison)] for every second of the recording"""
    return [(t, compare(shots[t], shots[t - window])) for t in range(int(run['start']), int(run['end']))]


def speed_rule(seen, start, q):
    normal = defaultdict(list)
    for t, pages in seen:
        if t < start + LEARN:
            for page, (_, _, times) in pages.items():
                if (ms := quantile(times, q)) is not None:
                    normal[page].append(ms)
    limits = {page: 2 * sorted(v)[len(v) // 2] + 5 for page, v in normal.items()}
    return lambda pages: any((ms := quantile(times, q)) is not None and ms > limits.get(page, 1e9) for page, (_, _, times) in pages.items())


def failing_rule(pages):
    return any(failing > FAILING for _, failing, _ in pages.values())


def score(run, seen, rule):
    fired = [(t, rule(pages)) for t, pages in seen]
    healthy = [f for t, f in fired if run['start'] + LEARN <= t < run['healthy_until']]
    noticed = defaultdict(list)
    for s in run['switched']:
        during = [(t, f) for t, f in fired if s['on'] <= t <= s['off']]
        hits = [t for t, f in during if f]
        # firing from the very first second is the previous fault, or the restart, still in the window: not a catch
        noticed[s['fault']].append('leftover' if during[0][1] else round(hits[0] - s['on'], 1) if hits else None)
    return {'false_alarms': sum(b and not a for a, b in zip([False] + healthy, healthy)),
            'false_seconds': sum(healthy), 'healthy_seconds': len(healthy), 'noticed_after': dict(noticed)}


def main():
    run, shots = load()
    scores = {}
    for window in WINDOWS:
        seen = looks(run, shots, window)
        rules = {'failing': failing_rule} | {name: speed_rule(seen, run['start'], q) for name, q in SPEEDS.items()}
        for name, rule in rules.items():
            s = scores[f'{name}, {window} s'] = score(run, seen, rule)
            print(f"{name:18}{window:3} s  false alarms {s['false_alarms']:3} ({s['false_seconds']:3} s of {s['healthy_seconds']})  ",
                  '  '.join(f'{fault} {after}' for fault, after in s['noticed_after'].items()))
    with open(f'{FOLDER}/scores.json', 'w') as f:
        json.dump(scores, f, indent=1)


if __name__ == '__main__':
    main()
