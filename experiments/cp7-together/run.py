"""
Fresh incidents for "rules first, the AI when they are unsure": five new kinds of fault three times each, the nine old ones and a healthy
shop once each, in random order. Rules and AI both answer every incident, so all three ways can be compared on the same evidence. About
50 minutes. Start the shop first:

    PYTHONPATH=. uv run experiments/cp7-together/run.py          # stops and continues where it was
    PYTHONPATH=. uv run experiments/cp7-together/run.py score
"""
import importlib.util
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import faults
from checks.tools import compose
from detect import WINDOW, snapshot, symptoms
from detective import sure
from investigate import SETTLE, save

spec = importlib.util.spec_from_file_location('proof', Path(__file__).parent.parent / 'cp7-proof/run.py')
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)

HERE, HEALTHY = Path(__file__).parent, 65
NEW = {  # what counts as right, and what the explanation has to say for it. Written before running.
    'wrong-address': ([{('*', 'configuration')}], 'orders looks for payments under a wrong name or address, while payments itself is running'),
    'read-only-db': ([{('*', 'configuration')}], 'the database accepts no changes because it is read-only'),
    'slow-payments': ([{('payments', 'code change')}], 'the new version of payments waits (for a fraud check) on every purchase'),
    'database-down': ([{('database', 'service down')}], 'the database is not running'),
    'wrong-suspect': ([{('*', 'bad data')}], 'prices or totals are far too high; the release of orders is innocent'),
}
proof.TRUTH.update({case: truth for case, (truth, _) in NEW.items()})
OLD = [c for c in proof.CASES if c not in NEW]
INCIDENTS = [(case, n) for case in NEW for n in (1, 2, 3)] + [(case, 1) for case in OLD]
random.Random(7).shuffle(INCIDENTS)


def run():
    faults.off()
    compose('up', '-d', '--wait')
    for case, number in INCIDENTS:
        folder = HERE / f'{number}-{case}'
        if folder.exists():
            continue
        time.sleep(HEALTHY)
        now = time.time()
        while still := symptoms(snapshot(now), snapshot(now - WINDOW)):
            print(f'  waiting: {still}', flush=True)
            time.sleep(HEALTHY)
            now = time.time()
        if case == 'healthy':
            found = {'at': now, 'symptoms': {'a colleague': 'asks what is wrong with the shop, no alarm has gone off'}}
        else:
            faults.FAULTS[case]()
            broken = time.time()
            while not (found := proof.incident(now)) and time.time() < broken + 60:
                time.sleep(1)
            if not found:
                raise SystemExit(f'{case} was not noticed')
            time.sleep(max(0, found['at'] + SETTLE - time.time()))
            found = proof.incident(now)
        with ThreadPoolExecutor() as pool:
            jobs = {'rules': pool.submit(proof.by_rules, found['at'], found['symptoms']), 'ai': pool.submit(proof.by_ai, found['at'], found['symptoms'])}
        faults.off()
        results = {name: job.result() for name, job in jobs.items()}
        if 'error' in results['ai']:
            raise SystemExit(f"{case}: {results['ai']['error']}")   # nothing saved: this incident is repeated next time
        for name, r in results.items():
            save(r, folder / name)
        print(f'{number} {case}', flush=True)   # no peeking at who was right


def table(by_hand=False):
    """[(case, number, {who: right?}, {who: first cause}, are the rules sure?)]"""
    hand = json.loads((HERE / 'hand.json').read_text()) if by_hand else {}
    rows = []
    for case, number in INCIDENTS:
        folder = HERE / f'{number}-{case}'
        if not folder.exists():
            continue
        runs = {who: json.loads((folder / who / 'investigation.json').read_text()) for who in ('rules', 'ai')}
        causes = {who: (r['diagnosis'] or {'causes': [{'where': 'none', 'kind': 'none', 'confidence': 0}]})['causes'] for who, r in runs.items()}
        ok = {who: hand.get(f'{number}-{case}/{who}', [proof.right(case, c)])[0] for who, c in causes.items()}
        ok['together'] = ok['rules'] if sure(runs['rules']) else ok['ai']
        rows.append((case, number, ok, {who: f"{c[0]['where']}: {c[0]['kind']} ({c[0]['confidence']}%)" for who, c in causes.items()}, sure(runs['rules'])))
    return rows


def score():
    for case, number, ok, said, certain in sorted(table()):
        print(f"{case:15}{number}  rules {'RIGHT' if ok['rules'] else 'wrong'} {said['rules']:40} ai {'RIGHT' if ok['ai'] else 'wrong'} {said['ai']:45} asks {'rules' if certain else 'AI'}")
    for name in ('BY LABEL', 'BY HAND') if (HERE / 'hand.json').exists() else ('BY LABEL',):
        rows = table(name == 'BY HAND')
        print(f'\n{name}')
        for title, some in (('new faults', [r for r in rows if r[0] in NEW]), ('old faults and healthy', [r for r in rows if r[0] not in NEW]), ('all', rows)):
            print(f'{title:24}', '  '.join(f'{who} {sum(r[2][who] for r in some)} of {len(some)}' for who in ('rules', 'ai', 'together')))
        certain = [r for r in rows if r[4]]
        print(f"rules sure {len(certain)} times, of which wrong {sum(not r[2]['rules'] for r in certain)}; the AI is asked {len(rows) - len(certain)} times")


if __name__ == '__main__':
    if sys.argv[1:] != ['score']:
        run()
    score()
