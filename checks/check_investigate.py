"""
Can the investigator see each fault, and does it keep to the rules? Uses a scripted model, so it needs no key and costs nothing.
Start the shop first, then:

    uv run -m checks.check_investigate
"""
import subprocess
import time
import faults
from checks.tools import check, compose
from investigate import STEPS, investigate, problems
from tools import FOLDER, SPECS, Tools

GOOD = {'causes': [{'where': 'orders', 'kind': 'code change', 'explanation': 'x', 'confidence': 90, 'evidence': ['E1.1']}], 'fix': 'x'}


def scripted(*turns):
    """A model that says these things, one per turn, and remembers whether it was forced to finish."""
    turns, forced = list(turns), []

    def model(contents, only_submit):
        forced.append(only_submit)
        name, arguments = turns.pop(0) if len(turns) > 1 else turns[0]
        return {'role': 'model', 'parts': [{'functionCall': {'name': name, 'args': arguments}}]}, 1
    model.forced = forced
    return model


# the rules
look = Tools(time.time())
bad = {**GOOD, 'causes': [{**GOOD['causes'][0], 'evidence': ['E9.9']}]}
run = investigate(time.time(), {'x': 'y'}, scripted(('service_state', {}), ('submit_diagnosis', bad), ('submit_diagnosis', GOOD)), look)
check('made-up evidence is sent back, real evidence accepted', run['turns'] == 3 and run['diagnosis'] == GOOD)
check('a cause without evidence is refused', problems({'causes': [{**GOOD['causes'][0], 'evidence': []}]}, look.lines))
endless = scripted(('service_state', {}))
run = investigate(time.time(), {'x': 'y'}, endless, Tools(time.time()))
check('it cannot go on forever', run['turns'] == STEPS and endless.forced[-2:] == [True, True] and run['diagnosis'] is None)
check('unknown tools and wrong arguments do no harm', 'no tool' in look.answer('drop_table', {}) and 'failed' in look.answer('service_state', {'a': 1}))
r = subprocess.run(['docker', 'compose', 'exec', '-T', '-e', 'PGOPTIONS=-c default_transaction_read_only=on', 'db', 'psql', '-U', 'postgres', '-d', 'shop',
                    '-c', 'DELETE FROM payments'], capture_output=True, text=True, cwd=FOLDER)
check('the way it reaches the database is read-only', 'read-only transaction' in r.stderr)

# the evidence: is the telling line there, for each fault?
TELLING = {
    'slow-database': [('step_times', 'ORDER BY created_at DESC'), ('database_state', 'table orders, ')],
    'bad-deploy': [('search_logs', 'KeyError: 3'), ('recent_changes', '+BULK_DISCOUNT = {1: 0, 2: 5}')],
    'payment-outage': [('service_state', 'payments: exited'), ('search_logs', 'payments did not answer')],
}
faults.off()
compose('up', '-d', '--wait')
time.sleep(5)
for fault, expected in TELLING.items():
    faults.FAULTS[fault]()
    noticed = time.time() + 4
    time.sleep(24)
    tools = Tools(noticed)
    answers = {name: tools.answer(name, {}) for name in SPECS}
    for name, text in expected:
        line = next((x for x in tools.lines.values() if text in x), None)
        check(f'{fault}: {name} shows it', line and text in answers[name], line and line.replace('\n', ' ')[:230])
    if fault == 'slow-database':
        check('slow-database: the index is missing', 'customer_id' not in next(x for x in tools.lines.values() if 'table orders, ' in x))
    everything = ' '.join(answers.values()).lower()
    check(f'{fault}: nothing gives it away', not any(w in everything for w in (*faults.FAULTS, 'faults.py', 'faultline', 'on purpose')))
    faults.off()
