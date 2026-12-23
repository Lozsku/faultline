"""
The demo video, from the pictures of experiments/cp8-demo/run.py (needs ffmpeg and Chrome):

    PYTHONPATH=. uv run --with pillow --with playwright python -m docs.media.cp8_demo
"""
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

FILM, MEDIA, FPS, W, H, BAR = Path('experiments/cp8-demo/film'), Path('docs/media'), 25, 1920, 1080, 90
BG, INK, DIM, YELLOW, GREEN, RED = '#0d1117', '#e6edf3', '#9aa4af', '#ffe600', '#00e676', '#ff1744'
font = lambda size: ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', size)
frames = json.loads((FILM / 'frames.json').read_text())
times = {t['fault']: t for t in json.loads(Path('experiments/cp8-demo/times.json').read_text())}
SAY = {'bad-deploy': ('A bad version goes live. It crashes when someone buys three of a product.', 'The rules know this pattern. No AI needed.'),
       'read-only-db': ('Now something the rules have never seen: the database stops accepting changes.', 'The rules are unsure, so the AI investigates.')}


def write(name):
    return subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-pix_fmt', 'yuv420p', '-crf', '19', name], stdin=subprocess.PIPE)


def card(*lines):
    """[(text, size, colour)], centred"""
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    y = (H - sum(size * 1.6 for _, size, _ in lines)) / 2
    for s, size, colour in lines:
        d.text((W / 2, y), s, font=font(size), fill=colour, anchor='ma')
        y += size * 1.6
    return img


def picture(file):
    img, p = Image.new('RGB', (W, H), BG), Image.open(file).convert('RGB')
    k = min(W / p.width, H / p.height)
    p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS)
    img.paste(p, ((W - p.width) // 2, (H - p.height) // 2))
    return img


def shot(frame, note, clock=''):
    img = Image.new('RGB', (W, H), BG)
    k = (H - BAR) / H
    p = Image.open(FILM / frame['file']).resize((round(W * k), H - BAR), Image.LANCZOS)
    img.paste(p, ((W - p.width) // 2, 0))
    d = ImageDraw.Draw(img)
    d.text((80, H - BAR / 2), note, font=font(30), fill=YELLOW, anchor='lm')
    d.text((W - 80, H - BAR / 2), clock, font=font(30), fill=INK, anchor='rm')
    return img


def incident(fault):
    """[(picture, seconds)]"""
    mine = [f for f in frames if f['fault'] == fault]
    start = next(f['at'] for f in mine if f['moment'] != 'healthy')
    first, second = SAY[fault]
    yield shot(mine[0], 'All is well.'), 2.5
    for f in mine:
        clock = f"{f['at'] - start:.0f} s after it broke"
        if f['moment'] == 'broken':
            yield shot(f, first, clock), 0.4
        elif f['moment'] in ('waiting', 'investigating'):
            yield shot(f, 'Noticed. Waiting for the last logs to arrive, then looking for the cause.', clock), 0.2
        elif f['moment'] == 'answer':
            yield shot(f, second, f"answered after {times[fault]['answered']:.0f} s"), 7
        elif f['moment'] == 'scroll':
            last = f
            yield shot(f, second, f"answered after {times[fault]['answered']:.0f} s"), 0.04
    yield shot(last, 'Every answer shows its evidence. A person decides what to do.'), 4


def main():
    with sync_playwright() as p:
        page = p.chromium.launch(channel='chrome').new_page(viewport={'width': 1200, 'height': 726}, device_scale_factor=2)
        page.set_content('<body style="margin:0;background:#0d1117">' + (MEDIA / 'architecture.svg').read_text())
        page.screenshot(path=FILM / 'architecture.png')
    story = [(card(('When a website breaks, somebody has to find out why.', 56, INK), ('Faultline does the first look by itself.', 44, YELLOW)), 4),
             (picture(FILM / 'architecture.png'), 7), *incident('bad-deploy'), *incident('read-only-db'),
             (card(('How often is it right?', 60, INK), ('I broke the shop 25 more times to find out.', 40, DIM)), 3),
             (picture(MEDIA / 'cp7-together.png'), 9),
             (card(('Rules first, AI when they are unsure', 56, INK), ('76% right, with 64% fewer AI investigations', 48, GREEN),
                   ('One small shop, and faults I built myself. The full story, mistakes included, is in the journal.', 30, DIM)), 6)]
    out = write(str(MEDIA / 'cp8-demo.mp4'))
    for img, seconds in story:
        data = img.tobytes()
        for _ in range(max(1, round(seconds * FPS))):
            out.stdin.write(data)
    out.stdin.close()
    assert out.wait() == 0
    # the README's short version: only the two incidents
    begin, end = 11, 11 + sum(max(1, round(s * FPS)) / FPS for f in SAY for _, s in incident(f))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(begin), '-to', f'{end:.2f}', '-i', str(MEDIA / 'cp8-demo.mp4'), '-vf',
                    'fps=5,scale=960:-1,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none', str(MEDIA / 'cp8-demo.gif')], check=True)


if __name__ == '__main__':
    main()
