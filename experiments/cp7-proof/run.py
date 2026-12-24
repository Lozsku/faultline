"""
The AI against plain rules: nine faults and a healthy shop, three rounds in random order. Each incident is investigated once by the
rules and by two independent AI investigators, all at the same time. About an hour. Start the shop first:

    PYTHONPATH=. uv run experiments/cp7-proof/run.py          # stops and continues where it was: finished incidents are skipped
    PYTHONPATH=. uv run experiments/cp7-proof/run.py score
"""
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import faults
from checks.tools import compose
from detect import WINDOW, snapshot, symptoms
from investigate import SETTLE, investigate, save
from rules import diagnose
from tools import SPECS, Tools

HERE = Path(__file__).parent
ROUNDS, HEALTHY = 3, 65   # seconds between incidents, so that "before" is really healthy
KNOWN = ('slow-database', 'bad-deploy', 'payment-outage')   # the rules were written with these at hand
CASES = ['slow-database', 'bad-deploy', 'payment-outage', 'slow-release', 'blocked-table', 'slow-bank', 'restarting', 'bad-prices', 'two-at-once',
         'healthy']  # written out: later faults must not change this experiment
# What counts as right, fixed before running. Each set is one thing to find; '*' is any place.
TRUTH = {
    'slow-database': [{('database', 'missing index')}],
    'bad-deploy': [{('orders', 'code change')}],
    'payment-outage': [{('payments', 'service down')}],
    'slow-release': [{('orders', 'code change')}],
    'blocked-table': [{('database', 'lock or blocked query')}],
    'slow-bank': [{('bank', 'slow dependency'), ('payments', 'slow dependency')}],
    'restarting': [{('payments', 'service down')}],
    'bad-prices': [{('*', 'bad data')}],
    'two-at-once': [{('database', 'missing index')}, {('payments', 'service down')}],
    'healthy': [{('*', 'nothing is wrong')}],
}


def right(case, causes):
    """One fault: the first cause must be it. Two at once: both must be somewhere in the list."""
    wanted = TRUTH[case]
    looked = causes if len(wanted) > 1 else causes[:1]
    return all(any((c['where'], c['kind']) in w or ('*', c['kind']) in w for c in looked) for w in wanted)


def incident(since):
    """The incident the detector opened, with everything it noticed since."""
    out = compose('logs', '--no-log-prefix', '--since', str(int(since)), 'detector')
    found = None
    for e in map(json.loads, (x for x in out.splitlines() if x.startswith('{'))):
        if e['at'] >= since and e['event'] == 'incident opened':
            found = {'at': e['at'], 'symptoms': e['symptoms']}
        elif e['at'] >= since and e['event'] == 'incident grew' and found:
            found['symptoms'] |= e['symptoms']
    return found


def by_ai(noticed, seen):
    try:
        return investigate(noticed, seen, tools=Tools(noticed))
    except RuntimeError as error:
        return {'error': str(error)}


def by_rules(noticed, seen):
    begin, tools = time.time(), Tools(noticed)
    for name in SPECS:
        tools.answer(name, {})
    return {'symptoms': seen, 'evidence': tools.lines, 'diagnosis': diagnose(tools.lines, doubt=False), 'seconds': round(time.time() - begin, 1)}


def run():
    faults.off()
    compose('up', '-d', '--wait')
    for number in range(1, ROUNDS + 1):
        order = random.Random(number).sample(CASES, len(CASES))
        for case in order:
            folder = HERE / f'{number}-{case}'
            if folder.exists():
                continue
            time.sleep(HEALTHY)
            now = time.time()
            while still := symptoms(snapshot(now), snapshot(now - WINDOW)):   # one slow moment: wait until it is healthy for a full minute
                print(f'  waiting: {still}', flush=True)
                time.sleep(HEALTHY)
                now = time.time()
            if case == 'healthy':
                found = {'at': now, 'symptoms': {'a colleague': 'asks what is wrong with the shop, no alarm has gone off'}}
            else:
                faults.FAULTS[case]()
                broken = time.time()
                while not (found := incident(now)) and time.time() < broken + 60:
                    time.sleep(1)
                if not found:
                    raise SystemExit(f'{case} was not noticed')
                time.sleep(max(0, found['at'] + SETTLE - time.time()))
                found = incident(now)
            with ThreadPoolExecutor() as pool:
                jobs = {'rules': pool.submit(by_rules, found['at'], found['symptoms']),
                        **{f'ai-{x}': pool.submit(by_ai, found['at'], found['symptoms']) for x in 'ab'}}
            faults.off()
            results = {name: job.result() for name, job in jobs.items()}
            if errors := [r['error'] for r in results.values() if 'error' in r]:
                raise SystemExit(f'{case}: {errors[0]}')   # nothing saved: this incident is repeated next time
            for name, r in results.items():
                save(r, folder / name)
            (folder / 'facts.json').write_text(json.dumps({'case': case, 'noticed_after': None if case == 'healthy' else round(found['at'] - broken, 1)}))
            print(f'{number} {case:15}', '  '.join(f"{n} {'RIGHT' if r['diagnosis'] and right(case, r['diagnosis']['causes']) else 'wrong'}" for n, r in results.items()), flush=True)


def results():
    """[(case, round, who, right?, first cause, confidence, seconds)]"""
    rows = []
    for file in sorted(HERE.glob('*/*/investigation.json')):
        number, case = file.parent.parent.name.split('-', 1)
        r = json.loads(file.read_text())
        causes = (r['diagnosis'] or {'causes': [{'where': 'none', 'kind': 'none', 'confidence': 0}]})['causes']
        rows.append((case, int(number), file.parent.name, right(case, causes), [f"{c['where']}: {c['kind']}" for c in causes], causes[0]['confidence'], r['seconds']))
    return rows


def by_hand(rows):
    """The same rows, corrected where reading the explanation showed that the label misleads (hand.json)."""
    hand = json.loads((HERE / 'hand.json').read_text())
    return [(case, number, who, hand.get(f'{number}-{case}/{who}', [ok])[0], *rest) for case, number, who, ok, *rest in rows]


def together(rows):
    """What if the AI is only asked when the rules are unsure? Thought of after seeing the results, so a hope and not a proof."""
    points, asked = 0, 0
    for case, number, who, ok, _, confidence, _ in rows:
        if who == 'rules':
            ai = [r[3] for r in rows if r[:2] == (case, number) and r[2] != 'rules']
            asked += confidence < 50
            points += sum(ai) / len(ai) if confidence < 50 else ok
    return points, asked


def score():
    rows = results()
    for case in CASES:
        print(f'\n{case}')
        for _, number, who, ok, causes, confidence, seconds in (r for r in rows if r[0] == case):
            print(f"  {number} {who:6} {'RIGHT' if ok else 'wrong'}  {confidence:3}%  {seconds:5} s  {' | '.join(causes)}")
    print()
    for name, table in (('BY LABEL, as planned', rows), ('AFTER READING THE EXPLANATIONS', by_hand(rows))):
        print(name)
        summary(table)


def summary(rows):
    for title, cases in (('known faults', KNOWN), ('harder faults', [c for c in CASES if c not in (*KNOWN, 'healthy')]), ('healthy', ['healthy']), ('all', CASES)):
        for who in ('rules', 'ai'):
            oks = [r[3] for r in rows if r[0] in cases and r[2].startswith(who)]
            print(f'{title:14}{who:6}{sum(oks):3} of {len(oks)}')
    sure = [r for r in rows if r[2] != 'rules' and r[5] >= 80]
    print(f"AI at least 80% sure: {len(sure)} times, of which wrong {sum(not r[3] for r in sure)}")
    unsure = [r for r in rows if r[2] == 'rules' and r[5] < 50]
    print(f"Rules at least 50% sure: {len(rows) // 3 - len(unsure)} times, of which wrong {sum(not r[3] for r in rows if r[2] == 'rules' and r[5] >= 50)}")
    points, asked = together(rows)
    print(f'Rules first, the AI only when they are unsure: {points:g} of {len(rows) // 3}, the AI is asked {asked} times\n')


if __name__ == '__main__':
    if sys.argv[1:] != ['score']:
        run()
    score()
