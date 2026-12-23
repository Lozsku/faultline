"""
Rules first, the AI only when the rules are unsure. This is what checkpoint 7 suggested.

    uv run detective.py                    # who should answer the incident that is open now, and what do they say?
"""
import json
import sys
import time
from investigate import SETTLE, investigate, open_incident, tell
from rules import diagnose
from tools import SPECS, Tools

SURE = 50   # the rules were right all 24 times they were at least this sure, and wrong all 6 times they weren't


def ask_rules(noticed, symptoms):
    time.sleep(max(0, noticed + SETTLE - time.time()))
    start, tools, looks = time.time(), Tools(noticed), []
    for name in SPECS:
        tools.answer(name, {})
        looks.append({'at': round(time.time(), 1), 'tool': name, 'arguments': {}, 'number': tools.asked})
    return {'model': 'rules', 'noticed': noticed, 'symptoms': symptoms, 'diagnosis': diagnose(tools.lines), 'evidence': tools.lines, 'looks': looks,
            'started': round(start, 1), 'turns': 0, 'tokens': 0, 'seconds': round(time.time() - start, 1), 'conversation': []}


def sure(run):
    return run['diagnosis']['causes'][0]['confidence'] >= SURE


def solve(noticed, symptoms, looking=lambda look: None, ai=investigate, rules=ask_rules):
    first = rules(noticed, symptoms)
    return first if sure(first) else ai(noticed, symptoms, looking=looking)


if __name__ == '__main__':
    incident = open_incident() or sys.exit('No incident is open.')
    run = solve(incident['at'], incident['symptoms'])
    if run['model'] == 'rules':
        print(f"The rules are sure, no AI needed ({run['seconds']} s):\n" + json.dumps(run['diagnosis']['causes'], indent=1))
    else:
        print('The rules are unsure, so the AI was asked.\n')
        tell(run)
