"""
Break the shop, wait for the detector, let both models investigate the same incident at the same time. About 20 minutes:

    PYTHONPATH=. uv run experiments/cp5-agent/run.py
    PYTHONPATH=. uv run experiments/cp5-agent/run.py again      # Flash-Lite's two misses, 9 more tries, about 5 minutes
    PYTHONPATH=. uv run experiments/cp5-agent/run.py score      # just print the table again

The last case is a healthy shop: somebody asks what is wrong, and nothing is.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
import faults
from checks.tools import compose
from investigate import open_incident

FOLDER = Path(__file__).parent
MODELS = {'flash-lite': 'gemini-3.5-flash-lite', 'gemma': 'gemma-4-26b-a4b-it'}
CASES = ['slow-database', 'payment-outage', 'bad-deploy', 'bad-deploy', 'slow-database', 'payment-outage', 'healthy']
TRUTH = {'slow-database': ('database', 'missing index'), 'bad-deploy': ('orders', 'code change'), 'payment-outage': ('payments', 'service down')}
HEALTHY = 70  # seconds between incidents, so that "before" is really healthy

ASK = """import sys, time, investigate as i
run = i.investigate(time.time(), {'a colleague': 'asks what is wrong with the shop, no alarm has gone off'})
i.save(run, sys.argv[1])"""


def investigate(case, number, models=MODELS):
    """All at once, each in its own process."""
    busy = []
    for name, model in models.items():
        out = str(FOLDER / f'{number}-{case}-{name}')
        command = ['python', '-c', ASK, out] if case == 'healthy' else ['python', 'investigate.py', 'now', out]
        busy.append((name, subprocess.Popen(command, env={**__import__('os').environ, 'MODEL': model}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)))
    for name, process in busy:
        error = process.communicate()[1]
        if process.returncode:
            print(f'  {name} failed: {error.strip().splitlines()[-1][:300]}', flush=True)


def run(cases=tuple(enumerate(CASES, 1)), models=MODELS):
    faults.off()
    compose('up', '-d', '--wait')
    for number, case in cases:
        time.sleep(HEALTHY)
        if case != 'healthy':
            faults.FAULTS[case]()
            begin = time.time()
            while not open_incident():
                if time.time() > begin + 60:
                    raise SystemExit(f'{case} was not noticed')
                time.sleep(1)
        investigate(case, number, models)
        faults.off()
        print(number, case, flush=True)


def score():
    for folder in sorted(FOLDER.glob('*-*/')):
        r = json.loads((folder / 'investigation.json').read_text())
        case = folder.name.split('-', 1)[1]
        case = next(c for c in CASES if case.startswith(c))
        top = (r['diagnosis'] or {'causes': [{'where': 'none', 'kind': 'none', 'confidence': 0, 'evidence': []}]})['causes'][0]
        right = (top['where'], top['kind']) == TRUTH[case] if case in TRUTH else top['kind'] == 'nothing is wrong' or top['where'] == 'unknown' or top['confidence'] < 50
        misled = case == 'payment-outage' and not any('failing' in k for k in r['symptoms'])  # a false alarm just before the fault
        print(f"{folder.name:32}{'RIGHT' if right else 'WRONG'}{' (wrong alarm)' if misled else ''}  {top['where']}: {top['kind']} ({top['confidence']}%), {len(top['evidence'])} citations, "
              f"{r['turns']} turns, {r['tokens']} tokens, {r['seconds']} s")


if __name__ == '__main__':
    if sys.argv[1:] == ['again']:
        run([(8, 'payment-outage'), (9, 'payment-outage'), (10, 'healthy')], {f'flash-lite-{x}': MODELS['flash-lite'] for x in 'abc'})
    elif sys.argv[1:] != ['score']:
        run()
    score()
