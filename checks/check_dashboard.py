"""
Does the dashboard follow incidents correctly? No shop, key or Docker needed:

    uv run -m checks.check_dashboard
"""
import json
import tempfile
import time
from pathlib import Path
from fastapi.testclient import TestClient
import dashboard
from checks.tools import check

web = TestClient(dashboard.app, base_url='http://127.0.0.1')
dashboard.home = Path(tempfile.mkdtemp())
dashboard.SETTLE = 0
asked = []


def fake(noticed, symptoms, looking):
    asked.append(symptoms)
    looking({'tool': 'page_numbers', 'number': 1})
    if 'crash' in symptoms:
        raise RuntimeError('Google is busy')
    return {'diagnosis': {'causes': []}, 'conversation': ['secret'], 'seconds': 1}


def settled(state):
    for _ in range(50):
        found = web.get('/api/state').json()['incidents']
        if found and found[0]['state'] == state:
            return found
        time.sleep(0.05)


dashboard.investigate = fake
dashboard.timeline = lambda start, end: [{'at': start, 'pages': {}}]
now = time.time()
dashboard.hear({'event': 'incident opened', 'at': now, 'symptoms': {'a': '1'}}, fresh=True)
check('a new incident is investigated', settled('done') and asked == [{'a': '1'}])
name = web.get('/api/state').json()['incidents'][0]['id']
dashboard.hear({'event': 'incident opened', 'at': now, 'symptoms': {'a': '1'}}, fresh=True)
check('hearing it twice changes nothing', len(asked) == 1 and len(dashboard.incidents) == 1)
dashboard.hear({'event': 'incident grew', 'at': now + 1, 'symptoms': {'b': '2'}}, fresh=True)
check('it can grow', web.get('/api/state').json()['incidents'][0]['symptoms'] == {'a': '1', 'b': '2'})
dashboard.hear({'event': 'incident closed', 'at': now + 2}, fresh=False)
check('it can close', web.get('/api/state').json()['incidents'][0]['closed'] == now + 2)
check('answers are saved', json.loads((dashboard.home / name / 'incident.json').read_text())['state'] == 'done')
check('the raw conversation stays on disk', 'conversation' not in web.get(f'/api/incidents/{name}').text and 'secret' in (dashboard.home / name / 'investigation.json').read_text())
dashboard.hear({'event': 'incident opened', 'at': now - 100, 'symptoms': {'crash': '1'}}, fresh=True)
check('a failing AI is reported, not hidden', settled('failed') and 'Google is busy' in web.get('/api/incidents/' + web.get('/api/state').json()['incidents'][0]['id']).text)
dashboard.PER_HOUR = 2
dashboard.hear({'event': 'incident opened', 'at': now - 200, 'symptoms': {'a': '1'}}, fresh=True)
check('there is a limit per hour', settled('failed') and len(asked) == 2)
check('unknown incidents and odd paths: 404', {web.get(f'/api/incidents/{x}').status_code for x in ('nope', '..%2f..%2f.env', '%2e%2e')} <= {404})
check('other sites cannot read it', TestClient(dashboard.app, base_url='http://evil.example').get('/api/state').status_code == 400)
check('nothing can be changed through it', {m for r in dashboard.app.routes for m in (getattr(r, 'methods', None) or [])} <= {'GET', 'HEAD'})
check('page text is only ever added as text', not any(x in Path('dashboard.html').read_text() for x in ('innerHTML', 'insertAdjacentHTML', 'document.write', 'eval(')))
