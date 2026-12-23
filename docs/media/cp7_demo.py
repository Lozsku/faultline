"""The scoreboard of checkpoint 7, as a clip and as a chart: PYTHONPATH=. uv run -m docs.media.cp7_demo (needs ffmpeg)"""
import importlib.util
import random
import subprocess
from PIL import Image, ImageDraw, ImageFont

spec = importlib.util.spec_from_file_location('run', 'experiments/cp7-proof/run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

OUT, FPS, W, H = 'docs/media/cp7-proof', 25, 1280, 760
BG, PANEL, INK, DIM, EMPTY = '#0d1117', '#161b22', '#e6edf3', '#8b949e', '#2b323c'
GREEN, RED, YELLOW = '#00e676', '#ff1744', '#ffe600'
font = lambda size: ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', size)
huge, big, body, small = font(58), font(27), font(19), font(17)
rows = run.results()
hand = {r[:3]: r[3] for r in run.by_hand(rows)}
label = {r[:3]: r[3] for r in rows}
order = [(case, n) for n in range(1, run.ROUNDS + 1) for case in random.Random(n).sample(run.CASES, len(run.CASES))]
WHO = ('rules', 'ai-a', 'ai-b')
EACH, READ, END = 0.42, 1.2, 3.5   # seconds per incident, before the reading starts, and at the end
changed = [k for k in label if label[k] != hand[k]]
reading = len(order) * EACH + READ
total = reading + len(changed) * 0.6 + 1.5 + END


def frame(t):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    done = order[:int(t / EACH) + 1]
    read = changed[:max(0, int((t - reading) / 0.6) + 1)] if t >= reading else []
    d.text((40, 24), 'Who finds the cause: plain rules or an AI?', font=big, fill=INK)
    d.text((330, 78), 'Rules', font=body, fill=DIM)
    d.text((560, 78), 'AI, two tries per incident', font=body, fill=DIM)
    points = {'rules': [], 'ai': []}
    for y, case in enumerate(run.CASES):
        top = 110 + y * 55
        d.text((40, top + 11), case.replace('-', ' '), font=body, fill=INK if case in [c for c, _ in done] else DIM)
        for n in range(1, run.ROUNDS + 1):
            for who in WHO:
                x = 330 + (n - 1) * 60 if who == 'rules' else 560 + (n - 1) * 128 + (who == 'ai-b') * 58
                k = (case, n, who)
                ok = (hand if k in read else label)[k] if (case, n) in done else None
                d.rounded_rectangle((x, top, x + 50, top + 45), 6, fill=EMPTY if ok is None else GREEN if ok else RED, outline=YELLOW if k in read else None, width=4)
                if ok is not None:
                    points[who[:2] if who != 'rules' else who].append(ok)
    for x, name, title in ((985, 'rules', 'Rules'), (1130, 'ai', 'AI')):
        share = sum(points[name]) / len(points[name])
        d.text((x, 118), title, font=big, fill=INK)
        d.text((x, 152), f'{share:.0%}', font=huge, fill=INK)
        d.text((x, 224), f'{sum(points[name])} of {len(points[name])}', font=small, fill=DIM)
    if t >= reading:
        d.text((985, 300), 'Then its reasons were read', font=body, fill=YELLOW)
        for i, line in enumerate(('It said "bad data", but never', 'noticed that prices were', '100,000 times too high.', 'Right label, wrong reason.')):
            d.text((985, 332 + i * 25), line, font=small, fill=INK)
    if t >= reading + len(changed) * 0.6 + 0.8:
        d.text((985, 476), 'And yet', font=body, fill=GREEN)
        for i, line in enumerate(('The rules were never wrong', 'when they were sure.', 'Let them go first, and ask', 'the AI only when they are not:', '27 of 30. Still to be proven.')):
            d.text((985, 508 + i * 25), line, font=small, fill=INK)
    d.text((40, H - 68), 'Green: found the cause. Red: did not. Yellow frame: changed after reading the explanation.', font=small, fill=DIM)
    d.text((40, H - 40), '30 real incidents in the order they happened. Both saw exactly the same kind of evidence.', font=small, fill=DIM)
    return img


ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
for i in range(int(total * FPS)):
    ffmpeg.stdin.write(frame(i / FPS).tobytes())
ffmpeg.stdin.close()
assert ffmpeg.wait() == 0
frame(total).save(f'{OUT}.png')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                'fps=5,scale=900:-1,split[a][b];[a]palettegen=max_colors=32[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)
