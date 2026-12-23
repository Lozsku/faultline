"""
The AI's rival: plain if-then rules, reading exactly the same evidence lines and answering in the same form. No AI, no key.

    uv run rules.py                    # diagnose the incident that is open now
    uv run rules.py <folder>           # diagnose from the evidence of a saved investigation
"""
import json
import re
import sys
from pathlib import Path

SLOWER, MORE = 3, 5   # a step is slow when it takes 3 times as long as before, and at least 5 ms more
FRESH = 1.0           # minutes: an older deployment was already there while everything still worked


def number(pattern, text):
    found = re.search(pattern, text)
    return float(found[1]) if found else None


def diagnose(lines):
    """lines: {id: evidence line}, from all six tools"""
    causes = []

    def add(where, kind, confidence, explanation, *evidence):
        if (where, kind) not in [(c['where'], c['kind']) for c in causes]:
            causes.append({'where': where, 'kind': kind, 'confidence': confidence, 'explanation': explanation, 'evidence': list(evidence)})

    deployed = {}  # {service: evidence id} of deployments that are new since things worked
    for e, text in lines.items():
        if (minutes := number(r'deployed (-?[\d.]+) minutes before', text)) is not None and minutes < FRESH:
            deployed[text.split()[0]] = e
    indexes = {m[1]: (e, m[2]) for e, text in lines.items() if (m := re.match(r'table (\w+), .*indexes: (.*)', text))}

    # 1. something is not running
    for e, text in lines.items():
        if (m := re.match(r'(orders|payments|db): (\w[\w ]*)', text)) and m[2] != 'running':
            add('database' if m[1] == 'db' else m[1], 'service down', 95, f'{m[1]} is not running.', e)
    # 2. queries are waiting for each other
    for e, text in lines.items():
        if number(r'waiting for a lock: (\d+)', text):
            add('database', 'lock or blocked query', 90, 'Queries are waiting for a lock.', e)
    # 3. a crash that wasn't there before
    for e, text in lines.items():
        if re.search(r' ERROR \| before: 0 times', text) and 'File "' in text:
            service = text.split()[0]
            if service in deployed:
                add(service, 'code change', 90, f'{service} crashes since its new version.', e, deployed[service])
            else:
                add(service, 'unknown', 40, f'{service} crashes, though nothing was deployed.', e)
    # 4. a step that takes much longer than before
    slow = []
    for e, text in lines.items():
        if m := re.match(r'\S+ > (\w+): (.*?) \| before: (.*?) \| during: (.*)', text, re.S):
            before, during = (number(r'^([\d.]+) ms', x) or 0 for x in (m[3], m[4]))
            if during > SLOWER * before and during - before > MORE:
                slow.append((e, m[1], m[2]))
    for e, service, step in slow:
        if table := re.search(r'(?:FROM|INTO|UPDATE) (\w+)', step):
            column = re.search(r'WHERE (\w+)', step)
            index, has = indexes.get(table[1], (None, ''))
            if column and index and column[1] not in has:
                add('database', 'missing index', 85, f'A query looks up {table[1]} by {column[1]}, which has no index.', e, index)
            elif service in deployed:
                add(service, 'code change', 75, f'A query of {service} is slow since its new version.', e, deployed[service])
            else:
                add('database', 'unknown', 40, 'A query is slow.', e)
    if not any(re.search(r'FROM|INTO|UPDATE', step) for *_, step in slow):
        if e := next((e for e, service, _ in slow if service == 'payments'), None):
            if 'payments' in deployed:
                add('payments', 'code change', 70, 'payments is slow since its new version.', e, deployed['payments'])
            else:
                add('bank', 'slow dependency', 70, 'payments is slow, but its queries are not: what remains is the bank.', e)
        elif slow:
            e, service, _ = slow[0]
            add(service, 'code change' if service in deployed else 'unknown', 60, f'{service} is slow.', e)
    # 5. errors without a crash say who did not answer
    if not causes:
        for e, text in lines.items():
            if re.search(r'ERROR \| before: 0 times', text) and (m := re.search(r'(\w+) did not answer', text)):
                add(m[1], 'unknown', 40, f'{m[1]} does not answer.', e)
    if not causes:
        for service, e in deployed.items():
            add(service, 'code change', 30, f'{service} was just deployed.', e)
    if not causes:
        hurt = any(re.search(r'during: [\d.]+ requests/s, (?!0%)', text) for text in lines.values())
        add(*(('unknown', 'unknown', 10, 'Something fails, but no rule fits.') if hurt else ('nowhere', 'nothing is wrong', 60, 'No rule fits.')))
    return {'causes': sorted(causes, key=lambda c: -c['confidence'])[:3], 'fix': ''}


if __name__ == '__main__':
    if sys.argv[1:]:
        found = diagnose(json.loads((Path(sys.argv[1]) / 'investigation.json').read_text())['evidence'])
    else:
        from investigate import open_incident
        from tools import SPECS, Tools
        tools = Tools((open_incident() or sys.exit('No incident is open.'))['at'])
        for tool in SPECS:
            tools.answer(tool, {})
        found = diagnose(tools.lines)
    print(json.dumps(found, indent=1))
