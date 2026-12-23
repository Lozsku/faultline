"""Rules, AI and both together on 25 fresh incidents: PYTHONPATH=. uv run --with pillow python -m docs.media.cp7b_chart"""
import importlib.util
from PIL import Image, ImageDraw, ImageFont

spec = importlib.util.spec_from_file_location('fresh', 'experiments/cp7-together/run.py')
fresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fresh)

BG, INK, DIM, GREEN, RED, YELLOW = '#0d1117', '#e6edf3', '#8b949e', '#00e676', '#ff1744', '#ffe600'
font = lambda size: ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', size)
rows = sorted(fresh.table(by_hand=True), key=lambda r: (r[0] not in fresh.NEW, list(fresh.proof.TRUTH).index(r[0]), r[1]))
new = [r for r in rows if r[0] in fresh.NEW]
img = Image.new('RGB', (1280, 760), BG)
d = ImageDraw.Draw(img)
d.text((40, 28), 'Rules first, the AI only when they are unsure: 25 fresh incidents', font=font(27), fill=INK)
for x, who, title in ((330, 'rules', 'Rules'), (580, 'ai', 'AI'), (830, 'together', 'Together')):
    points = [r[2][who] for r in rows]
    d.text((x, 88), title, font=font(24), fill=INK)
    d.text((x, 118), f'{sum(points) / len(points):.0%}', font=font(50), fill=INK)
    d.text((x + 118, 146), f'{sum(points)} of {len(points)}', font=font(18), fill=DIM)
cases = list(dict.fromkeys(r[0] for r in rows))
for y, case in enumerate(cases):
    top = 206 + y * 31 + (14 if case not in fresh.NEW else 0)
    d.text((40, top), case.replace('-', ' '), font=font(18), fill=INK)
    for i, (_, _, ok, _, certain) in enumerate(r for r in rows if r[0] == case):
        for x, who in ((330, 'rules'), (580, 'ai'), (830, 'together')):
            asked = who == 'together' and not certain
            d.rounded_rectangle((x + i * 48, top, x + i * 48 + 42, top + 24), 5, fill=GREEN if ok[who] else RED, outline=YELLOW if asked else None, width=4)
d.text((1010, 210), 'Five kinds of fault', font=font(18), fill=DIM)
d.text((1010, 234), 'nobody had seen', font=font(18), fill=DIM)
d.text((1010, 382), 'Nine old faults', font=font(18), fill=DIM)
d.text((1010, 406), 'and a healthy shop', font=font(18), fill=DIM)
asked = sum(not r[4] for r in rows)
d.text((40, 714), f'Green: found the cause. Red: did not. Yellow frame: the AI was asked, {asked} times instead of {len(rows)}.', font=font(18), fill=DIM)
img.save('docs/media/cp7-together.png')
