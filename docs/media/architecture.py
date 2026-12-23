"""Draws docs/media/architecture.svg: uv run docs/media/architecture.py"""
from html import escape

BG, PANEL, INK, DIM, LINE = '#0d1117', '#161b22', '#e6edf3', '#9aa4af', '#4b5563'
YELLOW, RED, GREEN, ORANGE = '#ffe600', '#ff1744', '#00e676', '#ff9100'
out = []


def text(x, y, s, size=17, fill=INK, weight=400, anchor='middle'):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>')


def box(x, y, w, h, title, *lines, edge=LINE):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{PANEL}" stroke="{edge}" stroke-width="2"/>')
    top = y + h / 2 - len(lines) * 11 + 6
    text(x + w / 2, top, title, 19, weight=600)
    for i, line in enumerate(lines, 1):
        text(x + w / 2, top + i * 22, line, 15, DIM)


def arrow(*points, label=None, at=None, color=LINE, anchor='middle'):
    out.append(f'<path d="M{" L".join(f"{x} {y}" for x, y in points)}" fill="none" stroke="{color}" stroke-width="2.5" marker-end="url(#{color[1:]})"/>')
    if label:
        text(*at, label, 15, DIM, anchor=anchor)


# the shop
out.append(f'<rect x="250" y="30" width="700" height="190" rx="14" fill="none" stroke="{LINE}" stroke-dasharray="5 6"/>')
text(270, 58, 'The shop, in Docker', 15, DIM, anchor='start')
box(30, 90, 160, 90, 'Customers', 'simulated')
box(290, 90, 170, 90, 'orders', 'FastAPI')
box(530, 90, 170, 90, 'payments', 'FastAPI')
box(760, 90, 160, 90, 'Postgres', '1,000,000 orders')
arrow((190, 135), (286, 135))
arrow((460, 135), (526, 135))
arrow((700, 135), (756, 135))
arrow((375, 180), (375, 200), (840, 200), (840, 184))
box(1010, 90, 160, 90, 'faults.py', '14 ways to break it', edge=RED)
arrow((1010, 135), (954, 135), color=RED)
# watching
box(290, 290, 410, 76, 'Logs, metrics, traces', 'OpenTelemetry, Loki, Prometheus, Tempo')
arrow((495, 220), (495, 286), label='everything they do', at=(507, 260), anchor='start')
box(30, 290, 190, 76, 'detect.py', 'are customers hurt?', edge=ORANGE)
arrow((290, 328), (224, 328))
box(790, 290, 380, 76, 'tools.py', 'six read-only looks, every line numbered')
arrow((700, 328), (786, 328))
# deciding
box(290, 450, 230, 90, 'rules.py', 'plain if-then', 'answers in about 1 second', edge=GREEN)
box(640, 450, 230, 90, 'investigate.py', 'AI agent (Gemini)', 'must cite its evidence', edge=YELLOW)
arrow((125, 366), (125, 495), (286, 495), label='incident opened', at=(137, 482), anchor='start', color=ORANGE)
arrow((520, 495), (636, 495), label='unsure', at=(577, 484), color=YELLOW)
arrow((840, 366), (840, 408), (755, 408), (755, 446))
arrow((840, 408), (405, 408), (405, 446))
box(290, 620, 580, 76, 'dashboard.py', 'likely cause and its evidence. A person decides.')
arrow((405, 540), (405, 616), label='sure', at=(417, 584), color=GREEN, anchor='start')
arrow((755, 540), (755, 616), color=YELLOW)

marks = ''.join(f'<marker id="{c[1:]}" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
                for c in (LINE, RED, ORANGE, YELLOW, GREEN))
open('docs/media/architecture.svg', 'w').write(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 726" font-family="Avenir Next, Segoe UI, Helvetica, Arial, sans-serif" role="img" aria-label="How Faultline works">'
    f'<defs>{marks}</defs><rect width="1200" height="726" rx="12" fill="{BG}"/>{"".join(out)}</svg>')
