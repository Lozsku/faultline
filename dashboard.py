"""
The dashboard: http://127.0.0.1:8200

    uv run dashboard.py                    # live: follows the detector, has every new incident investigated, rules first and then the AI, and saves both
    uv run dashboard.py replay <folder>    # shows saved incidents; needs no key, no Docker and no shop

It only watches. Nothing on the page can change the shop.
"""
import json
import subprocess
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path
import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from detect import EVERY, FAILING, PROMETHEUS, SERIES, SLOW, WINDOW, compare, key, quantile
from detective import solve
from investigate import SETTLE, save
from tools import FOLDER

BEFORE, AFTER = 60, 30      # seconds shown around an incident
LIVE = 180                  # seconds shown while all is well
PER_HOUR = 20               # investigations at most, so a nervous alarm can't use up the free requests

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost'])
incidents = {}              # {id: incident}, oldest first
live = {'points': [], 'listening': None}
replaying = sys.argv[1:2] == ['replay']
home = Path(sys.argv[2]) if replaying else FOLDER / 'investigations'


def timeline(start, end):
    """What the detector sees at each look: [{at, pages: {page: [share failing, slowest 5% in ms]}}]"""
    start, end = int(start) // EVERY * EVERY, int(end) // EVERY * EVERY
    r = httpx.get(f'{PROMETHEUS}/api/v1/query_range', timeout=15, params={'query': SERIES, 'start': start - WINDOW, 'end': end, 'step': EVERY})
    shots = defaultdict(dict)
    for series in r.raise_for_status().json()['data']['result']:
        for at, count in series['values']:
            shots[int(at)][key(series['metric'])] = float(count)
    points = []
    for at in range(start, end + 1, EVERY):
        pages = compare(shots[at], shots[at - WINDOW])
        points.append({'at': at, 'pages': {p: [round(failing, 3), (ms := quantile(times, 0.95)) and round(ms, 1)] for p, (_, failing, times) in pages.items() if p in SLOW}})
    return points


def keep(incident):
    folder = home / incident['id']
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'incident.json').write_text(json.dumps(incident, indent=1))


def look_into(incident):
    """Wait for the evidence to arrive, then find the cause: the rules, or the AI when they are unsure."""
    if sum('asked' in i and i['asked'] > time.time() - 3600 for i in incidents.values()) >= PER_HOUR:
        incident.update(state='failed', error=f'More than {PER_HOUR} investigations in an hour, so this one was skipped.')
        return
    incident.update(state='waiting', asked=time.time(), looks=[])
    time.sleep(max(0, incident['opened'] + SETTLE - time.time()))
    incident['state'] = 'investigating'
    try:
        run = solve(incident['opened'], dict(incident['symptoms']), looking=incident['looks'].append)
        save(run, home / incident['id'])
        incident['investigation'] = {k: v for k, v in run.items() if k != 'conversation'}
        incident['state'] = 'done' if run['diagnosis'] else 'failed'
        if not run['diagnosis']:
            incident['error'] = 'The AI used all its turns without reaching a diagnosis.'
    except Exception as error:  # the dashboard must survive whatever goes wrong here
        incident.update(state='failed', error=str(error)[:300] or type(error).__name__)
    keep(incident)


def finish(incident):
    """Once the page has calmed down again, save what it looked like."""
    time.sleep(max(0, incident['closed'] + AFTER + 5 - time.time()))
    try:
        incident['points'] = timeline(incident['opened'] - BEFORE, incident['closed'] + AFTER)
        keep(incident)
    except (httpx.HTTPError, KeyError) as error:
        print(f"could not save the timeline of {incident['id']}: {error!r}")


def hear(event, fresh):
    """One line from the detector. Only fresh incidents are investigated: the evidence of old ones is no longer 'now'."""
    now = [i for i in incidents.values() if not i['closed']]
    if event['event'] == 'incident opened':
        name = time.strftime('%Y-%m-%d-%H%M%S', time.localtime(event['at']))
        if name in incidents:
            return
        incident = incidents[name] = {'id': name, 'opened': event['at'], 'closed': None, 'symptoms': event['symptoms'], 'state': 'missed'}
        if fresh:
            threading.Thread(target=look_into, args=(incident,), daemon=True).start()
    elif event['event'] == 'incident grew' and now:
        now[-1]['symptoms'] = now[-1]['symptoms'] | event['symptoms']
    elif event['event'] == 'incident closed' and now:
        now[-1]['closed'] = event['at']
        if fresh:
            threading.Thread(target=finish, args=(now[-1],), daemon=True).start()
    elif event['event'] == 'watching' and now:
        now[-1]['closed'] = event['at']  # the detector restarted and forgot


def follow():
    """Listen to the detector for ever, also when it restarts."""
    heard = time.time() - 30
    while True:
        listen = subprocess.Popen(['docker', 'compose', 'logs', '-f', '--no-log-prefix', '--since', str(int(heard)), 'detector'],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=FOLDER)
        live['listening'] = listen  # it keeps running for as long as the detector does
        for line in listen.stdout:
            if line.startswith('{') and (event := json.loads(line))['at'] > heard:
                heard = event['at']
                hear(event, fresh=True)
        listen.wait()
        time.sleep(EVERY)


def watch():
    """Keep the last minutes at hand."""
    while True:
        try:
            live['points'] = timeline(time.time() - LIVE, time.time())
        except (httpx.HTTPError, ValueError, KeyError):
            live['points'] = []
        time.sleep(EVERY)


def load():
    for file in sorted(home.glob('*/incident.json')):
        incident = json.loads(file.read_text())
        if (run := file.with_name('investigation.json')).exists():
            incident['investigation'] = {k: v for k, v in json.loads(run.read_text()).items() if k != 'conversation'}
        incidents[incident['id']] = incident


@app.get('/')
def page():
    return FileResponse(FOLDER / 'dashboard.html')


@app.get('/api/state')
def state():
    return {'replaying': replaying, 'now': time.time(), 'detector': live['listening'] is not None and live['listening'].poll() is None, 'points': live['points'],
            'limits': {p: [FAILING, ms] for p, ms in SLOW.items()},
            'incidents': [{k: i.get(k) for k in ('id', 'opened', 'closed', 'symptoms', 'state')} for i in reversed(incidents.values())]}


@app.get('/api/incidents/{name}')
def incident(name: str):
    if name not in incidents:
        raise HTTPException(404)
    found = incidents[name]
    if 'points' in found or replaying:
        return found
    try:
        return found | {'points': timeline(found['opened'] - BEFORE, min(time.time(), (found['closed'] or time.time()) + AFTER))}
    except (httpx.HTTPError, KeyError):
        return found | {'points': []}


if __name__ == '__main__':
    load()
    if not replaying:
        threading.Thread(target=follow, daemon=True).start()
        threading.Thread(target=watch, daemon=True).start()
    print('http://127.0.0.1:8200')
    uvicorn.run(app, host='127.0.0.1', port=8200, log_level='warning')
