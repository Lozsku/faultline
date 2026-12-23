"""
Film the finished dashboard on two live incidents: one the rules know, one that needs the AI. Start the shop and `uv run dashboard.py` first:

    PYTHONPATH=. uv run --with playwright experiments/cp8-demo/run.py     # about 5 minutes
"""
import json
import shutil
import time
from pathlib import Path
import httpx
import faults

HERE, SITE = Path(__file__).parent, 'http://127.0.0.1:8200'
FILM = HERE / 'film'   # not in git: the video is made from it
TRUTH = {'bad-deploy': 'Version 1.1.0 of the orders service went live. It crashes when someone buys 3 of the same product.',
         'read-only-db': 'The database was switched to read-only. Customers can look, but nothing can be saved.'}


def newest():
    found = httpx.get(f'{SITE}/api/state').json()['incidents']
    return found[0] if found else None


def run():
    from playwright.sync_api import sync_playwright
    shutil.rmtree(FILM, ignore_errors=True)
    FILM.mkdir()
    frames, times = [], []
    with sync_playwright() as p:
        page = p.chromium.launch(channel='chrome').new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1.5).new_page()
        page.goto(SITE)

        def shoot(fault, moment):
            name = f'{len(frames):04}.jpg'
            page.screenshot(path=FILM / name, type='jpeg', quality=93)
            frames.append({'file': name, 'at': time.time(), 'fault': fault, 'moment': moment})

        for fault in TRUTH:
            while (last := newest()) and not last['closed']:
                time.sleep(1)
            time.sleep(45)
            page.goto(SITE)
            page.wait_for_timeout(1500)
            for _ in range(4):
                shoot(fault, 'healthy')
                page.wait_for_timeout(1000)
            old = last and last['id']
            faults.FAULTS[fault]()
            broken = time.time()
            while (now := newest()) is None or now['id'] == old or now['state'] not in ('done', 'failed'):
                if time.time() > broken + 150:
                    raise SystemExit(f'{fault}: no answer')
                shoot(fault, 'broken' if now is None or now['id'] == old else now['state'])
                page.wait_for_timeout(700)
            answered = time.time()
            page.wait_for_timeout(2500)
            shoot(fault, 'answer')
            for _ in range(60):
                page.mouse.wheel(0, 14)
                page.wait_for_timeout(30)
                shoot(fault, 'scroll')
            page.screenshot(path=HERE / f'{fault}.png', full_page=True)
            faults.off()
            while not (now := newest())['closed']:
                time.sleep(1)
            time.sleep(38)  # until the dashboard has saved the timeline
            shutil.copytree(f"investigations/{now['id']}", folder := HERE / now['id'])
            saved = json.loads((folder / 'incident.json').read_text())
            (folder / 'incident.json').write_text(json.dumps(saved | {'truth': TRUTH[fault]}, indent=1))
            found = saved.get('investigation') or {}
            top = (found.get('diagnosis') or {'causes': [{}]})['causes'][0]
            times.append({'fault': fault, 'noticed': round(now['opened'] - broken, 1), 'answered': round(answered - broken, 1), 'by': found.get('model'),
                          'cause': f"{top.get('where')}: {top.get('kind')}", 'error': saved.get('error')})
            print(times[-1], flush=True)
    (FILM / 'frames.json').write_text(json.dumps(frames))
    (HERE / 'times.json').write_text(json.dumps(times, indent=1))


if __name__ == '__main__':
    try:
        run()
    finally:
        faults.off()
