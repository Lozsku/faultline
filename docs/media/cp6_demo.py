"""The dashboard during a real incident, from the pictures taken by experiments/cp6-dashboard/run.py: uv run -m docs.media.cp6_demo (needs ffmpeg)"""
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FILM, OUT, FPS = Path('experiments/cp6-dashboard/film'), 'docs/media/cp6-dashboard', 20
font = ImageFont.truetype('/System/Library/Fonts/Avenir Next.ttc', 19)
ffmpeg = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x764', '-r', str(FPS), '-i', '-',
                           '-pix_fmt', 'yuv420p', '-crf', '18', f'{OUT}.mp4'], stdin=subprocess.PIPE)
for name, seconds, note in json.loads((FILM / 'frames.json').read_text()):
    img = Image.new('RGB', (1280, 764), '#232a34')
    img.paste(Image.open(FILM / name), (0, 0))
    d = ImageDraw.Draw(img)
    d.text((24, 729), note, font=font, fill='#ffe600')
    if seconds == 0.2:
        d.text((1256, 729), '5 times faster', font=font, fill='#e6edf3', anchor='ra')
    for _ in range(round(seconds * FPS)):
        ffmpeg.stdin.write(img.tobytes())
ffmpeg.stdin.close()
assert ffmpeg.wait() == 0
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{OUT}.mp4', '-vf',
                'fps=5,scale=900:-1,split[a][b];[a]palettegen=max_colors=48[p];[b][p]paletteuse=dither=none', f'{OUT}.gif'], check=True)
