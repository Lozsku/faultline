"""
The clip that follows one purchase through both services, 100 times slower than real life. With the shop running:

    uv run -m docs.media.cp2_demo record    # buy something, save its trace and log lines
    uv run -m docs.media.cp2_demo draw      # writes cp2-purchase.mp4 and .gif (needs ffmpeg)
"""
import json
import subprocess
import sys
import httpx
from PIL import Image, ImageDraw, ImageFont
from checks.check_watch import LOKI, spans, wait_for
from checks.tools import buy

SAVED, OUT = 'experiments/cp2-demo/purchase.json', 'docs/media/cp2-purchase'
SLOWER, FPS, W, H = 100, 25, 1280, 760
BG, PANEL, INK, DIM, EMPTY = '#0d1117', '#161b22', '#e6edf3', '#8b949e', '#484f58'
COLORS = {'orders': '#ffe600', 'payments': '#00e676'}
STEPS = ['buy something', 'look up the prices', 'save the order', 'save item 1', 'save item 2', 'ask payments',
         'charge the card', 'save the payment', 'read it back', 'mark as paid']
MENLO = '/System/Library/Fonts/Menlo.ttc'
big, body, small = (ImageFont.truetype(MENLO, s) for s in (26, 17, 15))
LEFT, RIGHT = 400, 1130  # where the bars live


def record():
    for _ in range(5):
        order_id = buy().json()['id']  # the last one counts, the others warm up
    query = {'query': f'{{service_name=~"orders|payments"}} | order_id="{order_id}"', 'since': '10m'}

    def logs():
        found = httpx.get(f'{LOKI}/loki/api/v1/query_range', params=query).json()['data']['result']
        lines = [(int(at), s['stream']['service_name'], s['stream']['trace_id'], text) for s in found for at, text in s['values']]
        return len(lines) >= 2 and sorted(lines)
    lines = wait_for(logs)
    tree = wait_for(lambda: len(found := spans(lines[0][2])) >= len(STEPS) and found)
    zero = tree[0][4]
    saved = {'trace_id': lines[0][2],
             'steps': [[service, name, (start - zero) / 1e6, (end - zero) / 1e6] for service, name, _, _, start, end in tree],
             'logs': [[service, (at - zero) / 1e6, text] for at, service, _, text in lines]}
    with open(SAVED, 'w') as f:
        json.dump(saved, f, indent=1)
    print(json.dumps(saved, indent=1))


def frame(ms, run):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    end = run['steps'][0][3]
    d.text((30, 22), 'One purchase, two services', font=big, fill=INK)
    clock = f'{min(ms, end):.0f} ms'
    d.text((W - 30 - big.getlength(clock), 22), clock, font=big, fill=COLORS['orders'] if ms >= end else DIM)
    for i, service in enumerate(COLORS):
        d.rectangle((30 + i * 130, 66, 44 + i * 130, 80), fill=COLORS[service])
        d.text((52 + i * 130, 64), service, font=small, fill=DIM)
    x = lambda t: LEFT + (RIGHT - LEFT) * t / end
    for row, ((service, _, a, b), step) in enumerate(zip(run['steps'], STEPS)):
        y, started, color = 104 + row * 42, ms >= a, COLORS[service]
        d.text((30 + (0 if row == 0 else 24), y + 5), step, font=body, fill=INK if started else EMPTY)
        d.rounded_rectangle((LEFT, y, RIGHT, y + 30), 5, fill=PANEL)
        if started:
            d.rounded_rectangle((x(a), y, max(x(min(ms, b)), x(a) + 4), y + 30), 3, fill=color)
        if ms >= b:
            d.text((RIGHT + 14, y + 6), f'{b - a:.1f} ms', font=small, fill=color)
    if ms < end:
        d.line((x(ms), 100, x(ms), 104 + len(STEPS) * 42), fill=INK, width=1)
    d.text((30, 548), f"The log lines, tied together by one id: {run['trace_id'][:16]}...", font=small, fill=DIM)
    d.rounded_rectangle((30, 574, W - 30, 680), 10, fill=PANEL)
    for row, (service, at, text) in enumerate(run['logs']):
        if ms >= at:
            d.text((50, 594 + row * 34), f'{at:5.1f} ms  {service:9} {text}', font=body, fill=COLORS[service])
    d.text((30, H - 42), f'A real purchase in Faultline, replayed {SLOWER} times slower', font=small, fill=DIM)
    return img


def draw():
    run = json.load(open(SAVED))
    assert len(run['steps']) == len(STEPS)
    seconds = run['steps'][0][3] / 1000 * SLOWER + 2.5  # hold the finished picture
    ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r',
                               str(FPS), '-i', '-', '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
    for i in range(int(seconds * FPS)):
        ffmpeg.stdin.write(frame(i / FPS * 1000 / SLOWER, run).tobytes())
    ffmpeg.stdin.close()
    assert ffmpeg.wait() == 0
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                    'fps=12.5,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)


if __name__ == '__main__':
    record() if sys.argv[1] == 'record' else draw()
