"""
Everything that can be tested without Docker, a key or the internet, in seconds: uv run pytest
The checks in checks/ need the running shop.
"""
import difflib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
import pytest
import faults
from detective import SURE, solve
from investigate import STEPS, investigate, problems
from rules import could_cause, diagnose

HOME = Path(__file__).parent.parent


def experiment(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), HOME / 'experiments' / name / 'run.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# the numbers in the README

def test_first_comparison():
    proof = experiment('cp7-proof')
    rows = proof.results()
    def score(rows, rules):
        return sum(r[3] for r in rows if (r[2] == 'rules') == rules)
    assert len(rows) == 90
    assert {(case, n) for case, n, *_ in rows} == {(case, n) for case in proof.CASES for n in range(1, proof.ROUNDS + 1)}   # later faults don't change it
    assert (score(rows, True), score(rows, False)) == (24, 52)                                     # by label
    assert (score(proof.by_hand(rows), True), score(proof.by_hand(rows), False)) == (24, 48)       # after reading


def test_fresh_comparison():
    rows = experiment('cp7-together').table(by_hand=True)
    assert len(rows) == 25
    assert [sum(r[2][who] for r in rows) for who in ('rules', 'ai', 'together')] == [14, 18, 19]
    assert sum(not r[4] for r in rows) == 9                                                        # times the AI is asked


def test_innocent_releases():
    run = experiment('cp9-innocent')
    rows = run.table(by_hand=True)
    def count(group, who, what):
        return sum(r[what][who] for r in rows if r[0] in group)
    assert len(rows) == 21
    assert [count(run.INNOCENT, who, 3) for who in run.WHO] == [12, 3, 10, 10]                     # innocent releases blamed, of 12
    assert [count(run.GUILTY, who, 3) for who in run.WHO] == [9, 9, 9, 9]                          # guilty ones blamed, of 9
    assert [count(run.INNOCENT, who, 2) for who in ('together-before', 'together-after', 'rules-after, ai-before')] == [0, 4, 3]


# the rules

@pytest.mark.parametrize('file', sorted((HOME / 'experiments').glob('cp7-*/*/rules/investigation.json')), ids=lambda f: f.parts[-3])
def test_rules_still_say_the_same(file):
    saved = json.loads(file.read_text())
    assert diagnose(saved['evidence'], doubt=False) == saved['diagnosis']
    changed = diagnose(saved['evidence']) != saved['diagnosis']
    assert changed == ('wrong-suspect' in file.parts[-3])       # doubting releases changes nothing but the trap


@pytest.mark.parametrize('file', sorted((HOME / 'experiments/cp9-innocent').glob('*/rules-*/investigation.json')), ids=lambda f: '/'.join(f.parts[-3:-1]))
def test_rules_of_checkpoint_9_still_say_the_same(file):
    saved = json.loads(file.read_text())
    assert diagnose(saved['evidence'], doubt=file.parts[-2] == 'rules-after') == saved['diagnosis']


def release_of(changes, name='orders'):
    '''The release as the evidence shows it.'''
    code = new = (HOME / f'shop/{name}.py').read_text()
    for a, b in changes:
        new = new.replace(a, b)
    return '\n'.join(difflib.unified_diff(code.splitlines(), new.splitlines(), f'shop/{name}.py', f'shop/{name}.py', n=1, lineterm=''))


INSERT = "INSERT INTO orders (customer_id, total_cents, status) VALUES (%s, %s, 'pending') RETURNING id"
CRASH = "log.info('order %s %s, %s cents, also bought %s', order_id, status, total, order.lines[1].product_id, extra={'order_id': order_id, 'status': status})"


@pytest.mark.parametrize('changes, failing, guilty', [
    (faults.HARMLESS_RELEASE, [INSERT], False),
    (faults.PAGE_RELEASE, [INSERT], False),
    (faults.WRONG_UNIT, [INSERT], True),
    (faults.BAD_LOG_LINE, [CRASH], True),                 # a log line is only innocent while it isn't the one that crashes
    (faults.NEARBY_RELEASE, [INSERT], True),              # really innocent: the rule can't see that, and stays on the safe side
    (faults.PAGE_RELEASE, [], True),                      # nothing known about what fails: no reason to let it go
    (faults.HARMLESS_RELEASE, [], False),
])
def test_could_this_release_have_done_it(changes, failing, guilty):
    assert could_cause(release_of(changes), failing) == guilty


@pytest.mark.parametrize('before', [0, 3])   # noticed late, the first crashes already count as "before"
def test_a_crashing_log_line_is_blamed(before):
    lines = {'E2.1': f'orders 1.1.0 ERROR | before: {before} times, during: 9 times | for example: Exception | File "/app/shop/orders.py", line 81, in place_order / {CRASH} / IndexError: list index out of range',
             'E4.1': f'orders 1.1.0 deployed 0.6 minutes before the incident was noticed. Code change:\n{release_of(faults.BAD_LOG_LINE)}'}
    assert diagnose(lines)['causes'][0]['kind'] == 'code change'


def test_rules_admit_when_nothing_fits():
    causes = diagnose({'E1.1': '/orders | before: 5.0 requests/s, 0% failing | during: 5.0 requests/s, 40% failing'})['causes']
    assert causes[0]['kind'] == 'unknown' and causes[0]['confidence'] < SURE


# rules first, then the AI

@pytest.mark.parametrize('confidence, who', [(95, 'rules'), (SURE, 'rules'), (SURE - 1, 'ai')])
def test_ai_is_only_asked_when_rules_are_unsure(confidence, who):
    rules = lambda noticed, symptoms: {'model': 'rules', 'diagnosis': {'causes': [{'confidence': confidence}]}}
    assert solve(0, {}, ai=lambda noticed, symptoms, looking: {'model': 'ai'}, rules=rules)['model'] == who


# the AI's side, with a stand-in for the model

class Tools:
    asked = 0

    def __init__(self):
        self.lines = {}

    def answer(self, name, arguments):
        self.asked += 1
        self.lines[f'E{self.asked}.1'] = 'payments: exited'
        return 'E1.1 payments: exited'


def call(name, **arguments):
    return {'role': 'model', 'parts': [{'functionCall': {'name': name, 'args': arguments}}]}, 10


def cause(*evidence):
    return {'causes': [{'where': 'payments', 'kind': 'service down', 'confidence': 90, 'explanation': '', 'evidence': list(evidence)}], 'fix': ''}


def test_invented_evidence_is_sent_back():
    answers = iter([call('service_state'), call('submit_diagnosis', **cause('E9.9')), call('submit_diagnosis', **cause('E1.1'))])
    run = investigate(0, {'/orders failing': '50%'}, model=lambda contents, only_submit: next(answers), tools=Tools())
    assert run['turns'] == 3 and run['diagnosis'] == cause('E1.1')
    assert 'do not exist' in json.dumps(run['conversation'])


def test_an_ai_that_never_answers_is_stopped():
    run = investigate(0, {}, model=lambda contents, only_submit: call('service_state'), tools=Tools())
    assert run['turns'] == STEPS and run['diagnosis'] is None


def test_a_cause_needs_evidence():
    assert problems({'causes': []}, {}) and problems(cause(), {}) and not problems(cause('E1.1'), {'E1.1': ''})


# the faults

def test_releases_still_fit_the_code():
    """Each release replaces pieces of the shop's code. If the shop changes, this notices before an experiment does."""
    lists = {name: value for name, value in vars(faults).items() if name.isupper() and isinstance(value, list) and value and isinstance(value[0], tuple)}
    assert len(lists) >= 4
    for name, changes in lists.items():
        code = (HOME / 'shop' / ('payments.py' if 'PAYMENTS' in name else 'orders.py')).read_text()
        for old, new in changes:
            assert code.count(old) == 1, (name, old)
            code = code.replace(old, new)
        compile(code, name, 'exec')


# the checks that need no shop either

@pytest.mark.parametrize('check', ['check_detect_math', 'check_dashboard'])
def test_checks(check):
    done = subprocess.run([sys.executable, '-m', f'checks.{check}'], cwd=HOME, capture_output=True, text=True, env=os.environ | {'PYTHONPATH': str(HOME)})
    assert done.returncode == 0, done.stdout + done.stderr
