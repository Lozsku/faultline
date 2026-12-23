"""Checkpoint 3 chart, drawn from the saved results: uv run docs/media/cp3_charts.py (prints the numbers too)"""
import json
import matplotlib.pyplot as plt
import numpy as np

BG, INK, DIM, GREY = '#0d1117', '#e6edf3', '#8b949e', '#6e7681'
COLORS = {'normal': '#00e676', 'slow-database': '#ffe600', 'bad-deploy': '#ff9100', 'payment-outage': '#ff1744'}
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'savefig.facecolor': BG, 'text.color': INK,
                     'axes.labelcolor': DIM, 'xtick.color': DIM, 'ytick.color': INK, 'axes.edgecolor': GREY,
                     'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 12})


def signals(fault, rep):
    folder = f'experiments/cp3-faults/{fault}-rep{rep}'
    rows = json.load(open(f'{folder}/results.json'))['rows']
    seen = json.load(open(f'{folder}/evidence.json'))
    buys = [r[1] for r in rows if r[0] == 'order']
    ms = lambda kind: np.median([r[2] * 1000 for r in rows if r[0] == kind])
    return {'Browse, median ms': ms('browse'), 'My orders, median ms': ms('history'),
            'Buy, median ms': ms('order'), 'Purchases failing, %': 100 * np.mean([b not in (201, 402) for b in buys]),
            'Purchases seen by payments': seen['lines'].get('payments', 0), 'Error lines in orders': seen['error_lines'].get('orders', 0)}


data = {fault: [signals(fault, rep) for rep in (1, 2, 3)] for fault in COLORS}
names = list(data['normal'][0])
fig, axes = plt.subplots(2, 3, figsize=(14, 6.6), sharey=True)
for ax, name in zip(axes.flat, names):
    top = max(run[name] for runs in data.values() for run in runs) or 1
    for i, (fault, runs) in enumerate(data.items()):
        v = [run[name] for run in runs]
        ax.barh(i, np.mean(v), color=COLORS[fault], height=0.62)
        ax.scatter(v, [i] * 3, color=INK, edgecolor=BG, s=26, zorder=3)
        ax.text(max(v) + top * 0.03, i, f'{np.mean(v):.1f}' if 'ms' in name else f'{np.mean(v):.0f}', va='center')
        print(f'{name:28}{fault:16}{np.mean(v):7.1f}  ({min(v):.1f}-{max(v):.1f})')
    ax.set_title(name, fontsize=13)
    ax.set_xlim(0, top * 1.2)
    ax.set_xticks([])
    ax.spines['bottom'].set_visible(False)
axes[0, 0].set_yticks(range(4), list(COLORS))
axes[0, 0].invert_yaxis()
fig.tight_layout()
fig.savefig('docs/media/cp3-fingerprints.png', dpi=150)
