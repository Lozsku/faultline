"""
Two real investigations, one right and one fooled: uv run -m docs.media.cp5_demo (needs ffmpeg). Writes cp5-agent.mp4 and .gif
"""
import json
import subprocess
import textwrap
from PIL import Image, ImageDraw, ImageFont

OUT, FPS, W, H, ACT = 'docs/media/cp5-agent', 25, 1280, 760, 13  # seconds per investigation
BG, PANEL, INK, DIM, EMPTY = '#0d1117', '#161b22', '#e6edf3', '#8b949e', '#484f58'
GREEN, YELLOW, RED = '#00e676', '#ffe600', '#ff1744'
big, body, small = (ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', s) for s in (26, 17, 15))
LABELS = {'page_numbers': 'page numbers', 'search_logs': 'logs', 'step_times': 'time of every step', 'recent_changes': 'recent code changes',
          'database_state': 'database', 'service_state': 'services'}
ACTS = [('3-bad-deploy-flash-lite', 'RIGHT', 'What really happened: exactly this, a new version that crashes on 3 of the same product.'),
        ('6-payment-outage-flash-lite', 'FOOLED', 'What really happened: payments was stopped. That change only reworded a log line.')]


def load(name):
    r = json.load(open(f'experiments/cp5-agent/{name}/investigation.json'))
    looks = []  # (what it looked at, number of the look)
    for m in r['conversation']:
        for p in m['parts']:
            if m['role'] == 'model' and 'functionCall' in p and p['functionCall']['name'] != 'submit_diagnosis':
                looks.append(LABELS[p['functionCall']['name']])
    return r, looks


def frame(act, t):
    name, verdict, truth = ACTS[act]
    r, looks = load.saved[name]
    cause, color = r['diagnosis']['causes'][0], GREEN if verdict == 'RIGHT' else RED
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    page, symptom = next(iter(r['symptoms'].items()))
    d.rounded_rectangle((30, 24, W - 30, 92), 10, fill=PANEL, outline=RED, width=2)
    d.text((52, 43), f'INCIDENT  buying is failing: {symptom}', font=big, fill=RED)
    d.text((30, 112), 'The AI looks at', font=body, fill=DIM)
    cited = {int(e[1:].split('.')[0]) for e in cause['evidence']}
    for i, look in enumerate(looks):
        if t < 1 + i * 0.4:
            break
        top, used = 142 + i * 52, t > 5.5 and i + 1 in cited
        d.rounded_rectangle((30, top, 330, top + 42), 8, fill=PANEL, outline=YELLOW if used else EMPTY, width=3 if used else 1)
        d.text((46, top + 11), look, font=body, fill=YELLOW if used else INK)
    if t > 4.5:
        d.rounded_rectangle((360, 112, W - 30, 340), 10, fill=PANEL)
        d.text((382, 128), f"{cause['where']}: {cause['kind']}", font=big, fill=INK)
        d.text((W - 210, 132), f"{cause['confidence']}% sure", font=body, fill=INK)
        text = cause['explanation'][:int((t - 4.5) * 160)]
        for i, line in enumerate(textwrap.wrap(text, 82)):
            d.text((382, 174 + i * 25), line, font=body, fill=INK)
    if t > 6.5:
        d.text((360, 358), 'because of', font=body, fill=DIM)
        for i, e in enumerate(cause['evidence'][:3]):
            top = 388 + i * 58
            line = ' '.join(r['evidence'][e].split())
            if 'KeyError' in line:
                line = 'logs: KeyError in orders.py, ' + line.split('|')[1].strip()
            if 'Code change' in line:
                changed = [x for x in r['evidence'][e].splitlines() if x.startswith('+') and not x.startswith('+++')]
                line = f"{line.split('. Code')[0]}: {(changed[1] if len(changed) > 2 else changed[0]).strip()}"
            d.rounded_rectangle((360, top, W - 30, top + 48), 8, fill=PANEL, outline=YELLOW, width=2)
            for j, part in enumerate(textwrap.wrap(line, 88)[:2]):
                d.text((376, top + 6 + j * 19), part, font=small, fill=INK)
    if t > 9:
        d.rounded_rectangle((30, 590, W - 30, 680), 10, fill=PANEL, outline=color, width=3)
        d.text((52, 604), verdict, font=big, fill=color)
        d.text((52, 645), truth, font=body, fill=INK)
    d.text((30, H - 56), f"A real investigation by {r['model']}, {r['seconds']:.0f} s in real life. Slowed down here so you can read it.", font=small, fill=DIM)
    d.text((30, H - 32), 'Yellow: the evidence it cites. It is never told what was broken.', font=small, fill=DIM)
    return img


load.saved = {name: load(name) for name, *_ in ACTS}
if __name__ == '__main__':
    ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r',
                               str(FPS), '-i', '-', '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
    for i in range(2 * ACT * FPS):
        ffmpeg.stdin.write(frame(i // (ACT * FPS), i % (ACT * FPS) / FPS).tobytes())
    ffmpeg.stdin.close()
    assert ffmpeg.wait() == 0
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                    'fps=4,scale=860:-1,split[a][b];[a]palettegen=max_colors=24[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)
