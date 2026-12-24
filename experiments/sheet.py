"""Every AI answer of checkpoints 7, 7b and 9 next to what really happened, so a person can check the verdicts: PYTHONPATH=. uv run experiments/sheet.py"""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).parent
REALLY = {
    'slow-database': 'The index behind the order history was dropped.',
    'bad-deploy': 'orders 1.1.0 crashes when someone buys 3 of the same product.',
    'payment-outage': 'The payments service was stopped.',
    'slow-release': 'orders 1.1.0 compares customer numbers as text, so the index is of no use.',
    'blocked-table': 'Something holds a lock on the payments table, so queries wait.',
    'slow-bank': 'The outside bank became 10 times slower.',
    'restarting': 'payments keeps going down for 4 s and coming back for 5 s.',
    'bad-prices': 'A price import multiplied all prices by 100,000. Totals no longer fit in the column.',
    'two-at-once': 'The index was dropped and payments was stopped. Both must be found.',
    'healthy': 'Nothing was wrong.',
    'wrong-address': 'orders was restarted with a typing error in the address of payments. payments itself is fine.',
    'read-only-db': 'The database was switched to read-only.',
    'slow-payments': 'payments 1.1.0 waits half a second on every purchase.',
    'database-down': 'The database was stopped.',
    'wrong-suspect': 'The same price import, seconds after a harmless release of orders.',
    'innocent-log': 'The bank became 10 times slower, just after payments 1.1.0 changed the words of a log line.',
    'innocent-page': 'The database was switched to read-only, just after orders 1.1.0 changed how many past orders another page shows.',
    'innocent-nearby': 'The database was switched to read-only, just after orders 1.1.0 swapped the two sides of a multiplication.',
    'wrong-unit': 'orders 1.1.0 multiplies every total by 100,000. Totals no longer fit in the column.',
    'bad-log-line': 'orders 1.1.0 has a log line that crashes when an order has only one line.',
}
out = ['# Every AI answer, to be checked by a person', '', 'Made by `experiments/sheet.py`. **Counted as** is the verdict used in the paper: '
       'first by label, then after an AI assistant (Claude) read the explanation. Changed verdicts are marked. The reasons are in each `hand.json`.', '']
for name in ('cp7-proof', 'cp7-together', 'cp9-innocent'):
    hand = json.loads((HERE / name / 'hand.json').read_text())
    spec = importlib.util.spec_from_file_location('run', HERE / name / 'run.py')
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    right = getattr(run, 'proof', run).right
    out += [f'## {name}', '']
    for case in REALLY:
        folders = sorted((HERE / name).glob(f'[123]-{case}'))
        out += [f'### {case}', '', f'**What really happened:** {REALLY[case]}', ''] if folders else []
        for file in [f for folder in folders for f in sorted(folder.glob('ai*/investigation.json'))]:
            key, found = '/'.join(file.parts[-3:-1]), json.loads(file.read_text())['diagnosis']
            label = right(case, found['causes'])
            changed, verdict = hand.get(key, [label])[0] != label, 'right' if hand.get(key, [label])[0] else 'wrong'
            out.append(f"- **{key}**, counted as **{verdict}**{' (changed after reading)' if changed else ''}")
            out += [f"  - {c['where']}: {c['kind']}, {c['confidence']}% sure. {c['explanation']}" for c in found['causes']] + [f"  - Suggested fix: {found['fix']}"]
        out += [''] if folders else []
(HERE / 'answers.md').write_text('\n'.join(out))
print(sum(line.startswith('- **') for line in out), 'answers,', sum('(changed' in line for line in out), 'changed,', sum('as **wrong' in line for line in out), 'wrong')
