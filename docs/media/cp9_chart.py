"""Who blames an innocent release, before and after checkpoint 9: PYTHONPATH=. uv run --with pillow python -m docs.media.cp9_chart"""
import importlib.util
from PIL import Image, ImageDraw, ImageFont

spec = importlib.util.spec_from_file_location('innocent', 'experiments/cp9-innocent/run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

BG, INK, DIM, GREEN, RED = '#0d1117', '#e6edf3', '#8b949e', '#00e676', '#ff1744'
font = lambda size: ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', size)
rows = run.table(by_hand=True)
COLUMNS = ((330, 'rules-before', 'Rules'), (540, 'rules-after', 'Rules that doubt'), (790, 'ai-before', 'AI'), (1000, 'ai-after', 'AI told to doubt'))
img = Image.new('RGB', (1280, 640), BG)
d = ImageDraw.Draw(img)
d.text((40, 28), 'Is the new release to blame? 21 fresh incidents', font=font(27), fill=INK)
for x, _, title in COLUMNS:
    d.text((x, 92), title, font=font(20), fill=INK)
y = 136
for title, group, wrong in (('The release is innocent', run.INNOCENT, True), ('The release did it', run.GUILTY, False)):
    some = [r for r in rows if r[0] in group]
    d.text((40, y), title, font=font(22), fill=INK)
    for x, who, _ in COLUMNS:
        d.text((x, y), f'blamed {sum(r[3][who] for r in some)} of {len(some)}', font=font(20), fill=INK)
    y += 40
    for case in group:
        d.text((40, y), case.replace('-', ' '), font=font(18), fill=DIM)
        for i, r in enumerate(r for r in some if r[0] == case):
            for x, who, _ in COLUMNS:
                d.rounded_rectangle((x + i * 48, y, x + i * 48 + 42, y + 24), 5, fill=RED if r[3][who] == wrong else GREEN)
        y += 32
    y += 26
d.text((40, 596), 'Green: right about the release. Red: blamed an innocent one.', font=font(18), fill=DIM)
img.save('docs/media/cp9-innocent.png')
