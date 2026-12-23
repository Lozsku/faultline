"""
The detector at work on the recording, 4 times faster than real life: uv run -m docs.media.cp4_demo (needs ffmpeg)
Writes cp4-detector.mp4 and .gif
"""
import json
import math
import subprocess
from PIL import Image, ImageDraw, ImageFont
from bench.alerts import FOLDER, load
from detect import FAILING, SLOW, WINDOW, compare, quantile, symptoms

OUT, FASTER, FPS, W, H, SCREEN = 'docs/media/cp4-detector', 4, 25, 1280, 760, 60  # seconds of history on screen
BG, PANEL, INK, DIM, EMPTY = '#0d1117', '#161b22', '#e6edf3', '#8b949e', '#484f58'
GREEN, YELLOW, RED = '#00e676', '#ffe600', '#ff1744'
PAGES = [('browse', '/products', 'look at products'), ('history', '/customers/{customer_id}/orders', 'look at my orders'),
         ('order', '/orders', 'buy something')]
MENLO = '/System/Library/Fonts/Menlo.ttc'
big, body, small = (ImageFont.truetype(MENLO, s) for s in (26, 17, 15))

run, shots = load()
customers = json.load(open(f'{FOLDER}/customers.json'))
rows = [(kind, status, took, customers['started'] + at) for kind, status, took, _, at in customers['rows']]
begin = run['switched'][0]['on'] - 15
end = run['switched'][2]['healed'] + 25
incidents, calm = [], 0  # the same rules as detect.py: a look every 2 s, closed after 3 calm ones
for t in range(int(begin) - 20, int(end) + 1, 2):
    found = symptoms(shots[t], shots[t - WINDOW])
    if found and (not incidents or incidents[-1]['closed']):
        incidents.append({'opened': t, 'closed': None, 'symptom': next(iter(found.items()))})
    calm = 0 if found else calm + 1
    if incidents and not incidents[-1]['closed'] and calm == 3:
        incidents[-1]['closed'] = t


def frame(now):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    open_now = next((i for i in incidents if i['opened'] <= now and (not i['closed'] or now < i['closed'])), None)
    broken = next((s for s in run['switched'] if s['on'] <= now < s['healed']), None)
    d.text((30, 22), 'The detector at work', font=big, fill=INK)
    x = lambda at: 330 + (W - 360) * (1 - (now - at) / SCREEN)
    pages = compare(shots[int(now)], shots[int(now) - WINDOW])
    for lane, (kind, page, title) in enumerate(PAGES):
        top, tall = 74 + lane * 160, 146
        _, failing, times = pages.get(page, (0, 0, {}))
        slowest = quantile(times, 0.95) or 0
        d.rounded_rectangle((30, top, W - 30, top + tall), 10, fill=PANEL)
        d.text((48, top + 14), title, font=body, fill=INK)
        d.text((48, top + 52), f'failing     {failing:5.0%}', font=body, fill=RED if failing > FAILING else DIM)
        d.text((48, top + 84), f'slowest 5%  {slowest:4.0f} ms', font=body, fill=YELLOW if slowest > SLOW[page] else DIM)
        for s in run['switched']:
            if s['on'] <= now and s['healed'] > now - SCREEN:
                a, b = max(x(s['on']), 330), min(x(s['healed']), W - 30)
                d.rectangle((a, top + 2, b, top + 6), fill=EMPTY)
        for k, status, took, at in rows:
            if k == kind and now - SCREEN <= at and at + took <= now:
                bad = status not in (200, 201, 402)
                slow = took * 1000 > SLOW[page]
                h = tall - 26 if bad else max(3, (tall - 26) * min(1, math.log10(max(took * 1000, 1)) / 3))
                d.line((x(at), top + tall - 8 - h, x(at), top + tall - 8), fill=RED if bad else YELLOW if slow else GREEN, width=1)
        for i in incidents:
            if now - SCREEN <= i['opened'] <= now:
                d.line((x(i['opened']), top, x(i['opened']), top + tall), fill=INK, width=2)
    d.rounded_rectangle((30, 562, W - 30, 672), 10, fill=PANEL, outline=RED if open_now else GREEN, width=3)
    if open_now:
        what, detail = open_now['symptom']
        fault = next(s for s in reversed(run['switched']) if s['on'] <= open_now['opened'])
        page = next(title for _, p, title in PAGES if what.startswith(p + ' '))
        d.text((52, 580), f"INCIDENT  {page}: {what.split()[-1]}, noticed after {open_now['opened'] - fault['on']:.0f} s", font=big, fill=RED)
        d.text((52, 626), detail, font=body, fill=INK)
    else:
        d.text((52, 580), 'no incident', font=big, fill=GREEN)
        if broken:
            d.text((52, 626), f"something broke {now - broken['on']:.0f} s ago", font=body, fill=DIM)
    d.text((30, H - 66), 'Every line is a customer. Grey bar on top: something is broken. White line: the moment the detector noticed.', font=small, fill=DIM)
    d.text((30, H - 38), f'A real recording of Faultline, {FASTER} times faster. The detector is never told what was broken.', font=small, fill=DIM)
    return img


if __name__ == '__main__':
    print([(round(i['opened'] - begin), i['closed'] and round(i['closed'] - begin), i['symptom']) for i in incidents])
    ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r',
                               str(FPS), '-i', '-', '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
    for i in range(int((end - begin) / FASTER * FPS)):
        ffmpeg.stdin.write(frame(begin + i * FASTER / FPS).tobytes())
    ffmpeg.stdin.close()
    assert ffmpeg.wait() == 0
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                    'fps=4,scale=720:-1,split[a][b];[a]palettegen=max_colors=16[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)
