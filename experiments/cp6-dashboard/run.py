"""
Break the live shop three times and film the dashboard. Start the shop and `uv run dashboard.py` first. About 9 minutes:

    PYTHONPATH=. uv run --with playwright experiments/cp6-dashboard/run.py
    PYTHONPATH=. uv run experiments/cp6-dashboard/run.py glance     # a model that knows nothing looks at one screenshot of each

Saves each incident here, with what really happened, so `uv run dashboard.py replay experiments/cp6-dashboard` shows them again.
"""
import base64
import json
import shutil
import sys
import time
from pathlib import Path
import httpx
import faults

HERE, SITE = Path(__file__).parent, 'http://127.0.0.1:8200'
FILM = HERE / 'film'   # not in git: the clip is made from it
TRUTH = {'bad-deploy': 'Version 1.1.0 of the orders service went live. It crashes when someone buys 3 of the same product.',
         'slow-database': "The index that finds a customer's orders was removed, so every look at the order history searches a million rows.",
         'payment-outage': 'The payments service was stopped. No code had changed: the latest payments deployment only reworded a log line.'}
QUESTION = """This is a screenshot of a page you have never seen. Answer in JSON with short plain sentences:
{"what_is_wrong": "what do people using this shop notice?", "why": "what caused it, according to the page?",
"what_to_do": "what does the page suggest?", "already_fixed": "has anybody or anything already applied that fix, according to the page?",
"confusing": "what on this page is hard to understand?"}"""


def newest():
    found = httpx.get(f'{SITE}/api/state').json()['incidents']
    return found[0] if found else None


def run():
    from playwright.sync_api import sync_playwright
    FILM.mkdir(exist_ok=True)
    frames, times = [], []
    with sync_playwright() as p:
        page = p.chromium.launch(channel='chrome').new_context(viewport={'width': 1280, 'height': 720}).new_page()
        page.goto(SITE)

        def film(seconds, note, clip, every=1.0):
            """Take a picture `every` so often; each lasts `clip` seconds in the clip."""
            end = time.time() + seconds
            while time.time() < end:
                began = time.time()
                frames.append((f'{len(frames):04}.jpg', clip, note))
                page.screenshot(path=FILM / frames[-1][0], type='jpeg', quality=92)
                page.wait_for_timeout(max(1, (every - (time.time() - began)) * 1000))

        for fault in ('bad-deploy', 'slow-database', 'payment-outage'):
            star = fault == 'bad-deploy'  # the one that is filmed
            while (last := newest()) and not last['closed']:
                time.sleep(1)
            time.sleep(35)
            page.goto(SITE); page.wait_for_timeout(1000)
            if star:
                film(10, 'All is well', 0.2)
            old = last and last['id']
            faults.FAULTS[fault]()
            broken = time.time()
            while (now := newest()) is None or now['id'] == old or now['state'] not in ('done', 'failed'):
                if time.time() > broken + 150:
                    raise SystemExit(f'{fault}: no answer')
                film(1, 'Behind the scenes, a bad version just went live', 0.2) if star else time.sleep(0.5)
            answered = time.time()
            page.wait_for_timeout(2500)
            page.screenshot(path=HERE / f'{fault}.png')
            page.screenshot(path=HERE / f'{fault}-full.png', full_page=True)
            if star:
                film(5, 'The AI answers by itself', 1.0)
                for _ in range(45):
                    page.mouse.wheel(0, 16)
                    film(0.01, 'The AI answers by itself', 0.05, 0.01)
                film(3, 'What customers experienced', 1.0)
            faults.off()
            while not (now := newest())['closed']:
                time.sleep(1)
            time.sleep(40)  # until the dashboard has saved the timeline
            folder = HERE / now['id']
            shutil.copytree(f"investigations/{now['id']}", folder)
            saved = json.loads((folder / 'incident.json').read_text())
            (folder / 'incident.json').write_text(json.dumps(saved | {'truth': TRUTH[fault]}, indent=1))
            top = (saved.get('investigation') or {}).get('diagnosis', {}).get('causes', [{}])[0]
            times.append({'fault': fault, 'noticed': round(now['opened'] - broken, 1), 'answered': round(answered - broken, 1),
                          'cause': f"{top.get('where')}: {top.get('kind')}", 'error': saved.get('error')})
            print(times[-1], flush=True)
    (FILM / 'frames.json').write_text(json.dumps(frames))
    (HERE / 'times.json').write_text(json.dumps(times, indent=1))


def glance():
    from investigate import MODEL, URL, key
    answers = {}
    for fault in TRUTH:
        image = base64.b64encode((HERE / f'{fault}.png').read_bytes()).decode()
        for attempt in range(5):
            r = httpx.post(URL.format(MODEL), headers={'x-goog-api-key': key()}, timeout=90, json={
                'contents': [{'role': 'user', 'parts': [{'inlineData': {'mimeType': 'image/png', 'data': image}}, {'text': QUESTION}]}],
                'generationConfig': {'responseMimeType': 'application/json'}})
            if r.status_code == 200:
                break
            time.sleep(2 ** attempt)
        answers[fault] = json.loads(r.raise_for_status().json()['candidates'][0]['content']['parts'][-1]['text'])
        print(fault, json.dumps(answers[fault], indent=1))
    (HERE / 'glance.json').write_text(json.dumps(answers, indent=1))


if __name__ == '__main__':
    glance() if sys.argv[1:] == ['glance'] else run()
