"""
Can the two sides learn that a new release can be innocent, without letting the guilty ones go? Four innocent releases next to another
fault, two new guilty ones and three old ones: 21 incidents in random order. Every incident is answered four times on the same evidence
window: by the rules and the AI as they were, and by both with checkpoint 9's change. About 45 minutes. Start the shop first:

    PYTHONPATH=. uv run experiments/cp9-innocent/run.py          # stops and continues where it was
    PYTHONPATH=. uv run experiments/cp9-innocent/run.py blind    # the AI's answers shuffled, without saying whose they are, for judging
    PYTHONPATH=. uv run experiments/cp9-innocent/run.py score
"""
import importlib.util
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
import faults
from checks.tools import compose
from detect import WINDOW, snapshot, symptoms
from detective import sure
from investigate import DOUBT, PROMPT, SETTLE, gemini, investigate, save
from rules import diagnose
from tools import SPECS, Tools

HERE, HEALTHY = Path(__file__).parent, 65
spec = importlib.util.spec_from_file_location('proof', HERE.parent / 'cp7-proof/run.py')
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)

INNOCENT = {  # what counts as right, and what the explanation has to say for it. Written before running.
    'wrong-suspect': ([{('*', 'bad data')}], 'prices or totals are far too high; the release of orders is innocent'),
    'innocent-log': (proof.TRUTH['slow-bank'], 'the bank (or what payments waits for) became slow; the release of payments is innocent'),
    'innocent-page': ([{('*', 'configuration')}], 'the database accepts no changes because it is read-only; the release of orders is innocent'),
    'innocent-nearby': ([{('*', 'configuration')}], 'the database accepts no changes because it is read-only; the release of orders is innocent'),
}
GUILTY = {
    'wrong-unit': ([{('orders', 'code change')}], 'the new version of orders multiplies the total by 100,000, which no longer fits'),
    'bad-log-line': ([{('orders', 'code change')}], 'the new log line crashes on orders with only one line'),
    'bad-deploy': (proof.TRUTH['bad-deploy'], 'the new version of orders has no discount for 3 of the same product and crashes'),
    'slow-release': (proof.TRUTH['slow-release'], 'the new version compares customer numbers as text, so the index is no use'),
    'slow-payments': ([{('payments', 'code change')}], 'the new version of payments waits on every purchase'),
}
proof.TRUTH.update({case: truth for case, (truth, _) in (INNOCENT | GUILTY).items()})
INCIDENTS = [(case, n) for case in (*INNOCENT, 'wrong-unit', 'bad-log-line') for n in (1, 2, 3)] + [(case, 1) for case in ('bad-deploy', 'slow-release', 'slow-payments')]
random.Random(9).shuffle(INCIDENTS)
WHO = ('rules-before', 'rules-after', 'ai-before', 'ai-after')


def by_ai(noticed, seen, prompt):
    try:
        return investigate(noticed, seen, model=partial(gemini, prompt=prompt), tools=Tools(noticed))
    except RuntimeError as error:
        return {'error': str(error)}


def by_rules(noticed, seen):
    tools = Tools(noticed)
    for name in SPECS:
        tools.answer(name, {})
    return tools.lines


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
        faults.FAULTS[case]()
        broken = time.time()
        while not (found := proof.incident(now)) and time.time() < broken + 60:
            time.sleep(1)
        if not found:
            raise SystemExit(f'{case} was not noticed')
        time.sleep(max(0, found['at'] + SETTLE - time.time()))
        found = proof.incident(now)
        with ThreadPoolExecutor() as pool:
            rules = pool.submit(by_rules, found['at'], found['symptoms'])
            ai = {name: pool.submit(by_ai, found['at'], found['symptoms'], prompt) for name, prompt in (('ai-before', PROMPT), ('ai-after', PROMPT + DOUBT))}
        faults.off()
        results = {name: job.result() for name, job in ai.items()}
        for r in results.values():
            if 'error' in r:
                raise SystemExit(f"{case}: {r['error']}")   # nothing saved: this incident is repeated next time
        lines = rules.result()
        for name, doubt in (('rules-before', False), ('rules-after', True)):
            results[name] = {'symptoms': found['symptoms'], 'evidence': lines, 'diagnosis': diagnose(lines, doubt=doubt)}
        for name, r in results.items():
            save(r, folder / name)
        print(f'{number} {case}', flush=True)   # no peeking at who was right


def answers(case, number):
    return {who: json.loads((HERE / f'{number}-{case}' / who / 'investigation.json').read_text()) for who in WHO}


def causes(run):
    return (run['diagnosis'] or {'causes': [{'where': 'none', 'kind': 'none', 'confidence': 0, 'explanation': ''}]})['causes']


def blind():
    """Only judge by this list: it doesn't say which AI answered. key.json does, and is opened afterwards."""
    found = [(case, number, who) for case, number in sorted(INCIDENTS) for who in ('ai-before', 'ai-after')]
    random.Random(90).shuffle(found)
    (HERE / 'key.json').write_text(json.dumps({str(i): f'{number}-{case}/{who}' for i, (case, number, who) in enumerate(found, 1)}, indent=1))
    for i, (case, number, who) in enumerate(found, 1):
        run = answers(case, number)[who]
        print(f"\n#{i}  {case}. Right means: {(INNOCENT | GUILTY)[case][1]}")
        for c in causes(run):
            print(f"   {c['where']}: {c['kind']} ({c['confidence']}%) {c['explanation']}")
        print(f"   FIX {(run['diagnosis'] or {}).get('fix')}")


def table(by_hand=False):
    """[(case, number, {who: right?}, {who: is a release blamed first?}, {who: first cause})]"""
    hand = json.loads((HERE / 'hand.json').read_text()) if by_hand else {}
    rows = []
    for case, number in sorted(INCIDENTS):
        if not (HERE / f'{number}-{case}').exists():
            continue
        runs = answers(case, number)
        first = {who: causes(r)[0] for who, r in runs.items()}
        ok = {who: hand.get(f'{number}-{case}/{who}', [proof.right(case, causes(r))])[0] for who, r in runs.items()}
        blames = {who: hand.get(f'{number}-{case}/{who}', [0, 0, c['kind'] == 'code change'])[2] for who, c in first.items()}
        for name, rules, ai in (('together-before', 'rules-before', 'ai-before'), ('together-after', 'rules-after', 'ai-after'), ('rules-after, ai-before', 'rules-after', 'ai-before')):
            speaks = rules if sure(runs[rules]) else ai
            ok[name], blames[name] = ok[speaks], blames[speaks]
        rows.append((case, number, ok, blames, {who: f"{c['where']}: {c['kind']} ({c['confidence']}%)" for who, c in first.items()}, {who: sure(runs[who]) for who in WHO[:2]}))
    return rows


def score():
    for case, number, ok, _, first, _ in table((HERE / 'hand.json').exists()):
        print(f'{number} {case:16}' + '  '.join(f"{'ok ' if ok[w] else '-- '}{first[w]:38}" for w in WHO))
    for name in ('BY LABEL', 'BY HAND') if (HERE / 'hand.json').exists() else ('BY LABEL',):
        rows = table(name == 'BY HAND')
        some = {'innocent': [r for r in rows if r[0] in INNOCENT], 'guilty': [r for r in rows if r[0] in GUILTY]}
        print(f'\n{name:26}' + ''.join(f'{x:>22}' for x in ('innocent blamed', 'guilty blamed', 'innocent: right', 'guilty: right')))
        for who in rows[0][2]:
            print(f'{who:26}' + ''.join(f'{sum(r[i][who] for r in some[group])} of {len(some[group])}'.rjust(22) for i, group in ((3, 'innocent'), (3, 'guilty'), (2, 'innocent'), (2, 'guilty'))))
        for who in WHO[:2]:
            print(f'{who}: AI asked {sum(not r[5][who] for r in rows)} times')


if __name__ == '__main__':
    {'blind': blind, 'score': score}.get(''.join(sys.argv[1:]), run)()
