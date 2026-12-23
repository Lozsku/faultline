"""
The seismograph clip: one line per customer while the three faults are switched on and off. With the shop running and traffic stopped:

    uv run -m docs.media.cp3_demo record    # about a minute
    uv run -m docs.media.cp3_demo draw      # writes cp3-seismograph.mp4 and .gif (needs ffmpeg)
"""
import json
import math
import subprocess
import sys
import threading
import time
from PIL import Image, ImageDraw, ImageFont
import faults

SAVED, OUT = 'experiments/cp3-demo/run.json', 'docs/media/cp3-seismograph'
RATE = 50  # 2,000 requests in 40 s
PLAN = [(4, 'slow-database'), (11, 'off'), (15, 'bad-deploy'), (25, 'off'), (31, 'payment-outage'), (37, 'off')]  # seconds
FPS, W, H, WINDOW = 25, 1280, 760, 12  # seconds of history on screen
BG, PANEL, INK, DIM, EMPTY = '#0d1117', '#161b22', '#e6edf3', '#8b949e', '#484f58'
GREEN, YELLOW, RED = '#00e676', '#ffe600', '#ff1744'
LANES = [('browse', 'look at products'), ('history', 'look at my orders'), ('order', 'buy something')]
MENLO = '/System/Library/Fonts/Menlo.ttc'
big, body, small = (ImageFont.truetype(MENLO, s) for s in (26, 17, 15))


def record():
    faults.off()
    switched = []
    replay = subprocess.Popen(['docker', 'compose', 'run', '--rm', '--no-deps', '-T', 'traffic', 'python', '-m', 'bench.traffic', 'replay', str(RATE)],
                              stdout=subprocess.PIPE, text=True)
    zero = time.time()
    output = []
    reader = threading.Thread(target=lambda: output.append(replay.stdout.read()))
    reader.start()
    for at, what in PLAN:
        time.sleep(max(0, zero + at - time.time()))
        start = time.time() - zero
        faults.off() if what == 'off' else faults.FAULTS[what]()
        switched.append([what, zero + start, time.time()])
    reader.join()
    run = json.loads(output[0])
    rows = run['rows']
    switched = [[what, round(a - run['started'], 2), round(b - run['started'], 2)] for what, a, b in switched]
    with open(SAVED, 'w') as f:
        json.dump({'switched': switched, 'rows': rows}, f)
    print(switched, len(rows), 'customers')


def spike(took, tall):
    """Height of a line: 1 ms is flat, 1 s fills the lane. Each step of 10 is a third."""
    return max(3, tall * min(1, math.log10(max(took * 1000, 1)) / 3))


def frame(now, run):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((30, 22), 'Three faults, three fingerprints', font=big, fill=INK)
    on = None
    for what, start, end in run['switched']:
        if now >= start:
            on = None if what == 'off' and now >= end else (on if what == 'off' else what)
    label = on or 'all is well'
    d.text((W - 30 - big.getlength(label), 22), label, font=big, fill=RED if on else GREEN)
    x = lambda at: 250 + (W - 280) * (1 - (now - at) / WINDOW)
    for lane, (kind, title) in enumerate(LANES):
        top, tall = 84 + lane * 200, 180
        d.rounded_rectangle((30, top, W - 30, top + tall), 10, fill=PANEL)
        d.text((48, top + 18), title, font=body, fill=INK)
        recent = [r for r in run['rows'] if r[0] == kind and now - 1.5 <= r[4] + r[2] <= now]
        failed = sum(r[1] not in (200, 201, 402) for r in recent)
        if recent:
            typical = sorted(r[2] for r in recent)[len(recent) // 2] * 1000
            d.text((48, top + 52), f'{typical:.0f} ms', font=big, fill=DIM if failed else INK)
            d.text((48, top + 92), f'{100 * failed / len(recent):.0f}% failing' if failed else 'no failures', font=small, fill=RED if failed else DIM)
        for what, start, end in run['switched']:
            if what != 'off' and now - WINDOW <= start <= now:
                d.line((x(start), top, x(start), top + tall), fill=EMPTY, width=1)
        for k, status, took, _, at in run['rows']:
            if k == kind and now - WINDOW <= at and at + took <= now:
                bad = status not in (200, 201, 402)
                slow = took > {'browse': 0.008, 'history': 0.008, 'order': 0.3}[kind]
                h = spike(took, tall - 20) if not bad else tall - 20
                d.line((x(at), top + tall - 10 - h, x(at), top + tall - 10), fill=RED if bad else YELLOW if slow else GREEN, width=2)
    d.text((30, H - 60), 'Every line is a customer. Taller is slower;  green: fine   yellow: slow   red: failed', font=small, fill=DIM)
    d.text((30, H - 34), 'A real 40 second run of Faultline, at real speed', font=small, fill=DIM)
    return img


def draw():
    run = json.load(open(SAVED))
    end = max(r[4] for r in run['rows']) + 1
    ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r',
                               str(FPS), '-i', '-', '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
    for i in range(int(end * FPS)):
        ffmpeg.stdin.write(frame(i / FPS, run).tobytes())
    ffmpeg.stdin.close()
    assert ffmpeg.wait() == 0
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                    'fps=4,scale=720:-1,split[a][b];[a]palettegen=max_colors=16[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)


if __name__ == '__main__':
    record() if sys.argv[1] == 'record' else draw()
