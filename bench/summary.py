"""
The numbers behind a set of runs, in milliseconds:

    uv run -m bench.summary experiments/cp1-normal/rate*
"""
import json
import statistics
import sys

for path in sys.argv[1:]:
    run = json.load(open(f'{path}/results.json'))
    rows = run['rows']
    wrong = sum(status not in (200, 201, 402) for _, status, *_ in rows)
    late = sorted(row[3] * 1000 for row in rows)
    print(f"{path.split('/')[-1]}: {len(rows)} requests, {wrong} errors, {sum(r[1] == 402 for r in rows)} declined, "
          f"{len(rows) / run['seconds']:.0f}/s, sent late median {statistics.median(late):.1f}, p99 {late[int(0.99 * len(late))]:.1f}")
    for kind in ('browse', 'history', 'order'):
        t = sorted(row[2] * 1000 for row in rows if row[0] == kind)
        print(f'    {kind:8}{len(t):5}  median {statistics.median(t):6.1f}  p95 {t[int(0.95 * len(t))]:6.1f}  '
              f'p99 {t[int(0.99 * len(t))]:6.1f}  slowest {t[-1]:6.1f}')
