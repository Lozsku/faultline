"""Checkpoint 5 chart, drawn from the saved investigations: uv run docs/media/cp5_charts.py"""
import json
from pathlib import Path
import matplotlib.pyplot as plt

BG, INK, DIM, GREY = '#0d1117', '#e6edf3', '#8b949e', '#6e7681'
RED, ORANGE, GREEN = '#ff1744', '#ff9100', '#00e676'
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'savefig.facecolor': BG, 'text.color': INK, 'font.size': 13})
CASES = ['bad-deploy', 'slow-database', 'payment-outage', 'healthy']
TRUTH = {'slow-database': ('database', 'missing index'), 'bad-deploy': ('orders', 'code change'), 'payment-outage': ('payments', 'service down'),
         'healthy': ('nowhere', 'nothing is wrong')}
OURS = ('7-healthy-flash-lite', '9-payment-outage')  # the form had no "nothing is wrong"; the alarm named the wrong page
MISSING = {('gemma', 'slow-database'): 1, ('gemma', 'payment-outage'): 1, ('gemma', 'bad-deploy'): 1}  # Google was too busy
found = {}
for folder in sorted(Path('experiments/cp5-agent').glob('*-*/'), key=lambda f: int(f.name.split('-')[0])):
    r = json.loads((folder / 'investigation.json').read_text())
    case, model = next(c for c in CASES if c in folder.name), 'gemma' if folder.name.endswith('gemma') else 'flash-lite'
    top = r['diagnosis']['causes'][0]
    right = (top['where'], top['kind']) == TRUTH[case] or case == 'healthy' and top['where'] == 'unknown'
    found.setdefault((model, case), []).append((ORANGE if folder.name.startswith(OURS) else GREEN if right else RED, r['seconds']))

fig, axes = plt.subplots(1, 2, figsize=(13, 4.9), gridspec_kw={'width_ratios': [8, 3]}, sharey=True)
for ax, model, title in zip(axes, ('flash-lite', 'gemma'), ('Gemini 3.5 Flash-Lite', 'Gemma 4 26B')):
    for y, case in enumerate(CASES):
        tries = found.get((model, case), []) + [(None, None)] * MISSING.get((model, case), 0)
        for x, (color, seconds) in enumerate(tries):
            ax.add_patch(plt.Rectangle((x + 0.06, y + 0.12), 0.88, 0.76, facecolor=color or BG, edgecolor=color or GREY, linewidth=1.5))
            ax.text(x + 0.5, y + 0.5, f'{seconds:.0f} s' if seconds else 'busy', ha='center', va='center', color=BG if color else DIM, fontsize=12)
    ax.set_xlim(0, 8 if model == 'flash-lite' else 3)
    ax.set_ylim(4, 0)
    ax.set_yticks([y + 0.5 for y in range(4)], [c.replace('-', ' ') for c in CASES])
    ax.set_xticks([])
    ax.tick_params(length=0, colors=INK)
    ax.spines[:].set_visible(False)
    ax.set_title(title, loc='left', fontsize=14)
fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, facecolor=c, edgecolor=e) for c, e in ((GREEN, GREEN), (RED, RED), (ORANGE, ORANGE), (BG, GREY))],
           labels=['right', 'wrong', 'our fault: missing answer or wrong alarm', 'model unavailable'], ncol=4, frameon=False, loc='lower center')
fig.tight_layout(rect=(0, 0.09, 1, 1))
fig.savefig('docs/media/cp5-agent.png', dpi=150)
