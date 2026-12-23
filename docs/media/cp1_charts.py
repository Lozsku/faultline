"""Checkpoint 1 charts, drawn from the saved results: uv run docs/media/cp1_charts.py"""
import json
import matplotlib.pyplot as plt
import numpy as np

BG, INK, DIM, GREY, YELLOW = '#0d1117', '#e6edf3', '#8b949e', '#6e7681', '#ffe600'
RED, ORANGE, GREEN = '#ff1744', '#ff9100', '#00e676'
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'savefig.facecolor': BG, 'text.color': INK,
                     'axes.labelcolor': DIM, 'xtick.color': INK, 'ytick.color': DIM, 'axes.edgecolor': GREY,
                     'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 12})
KINDS = {'browse': ('look at products', GREEN), 'history': ('look at my orders', YELLOW), 'order': ('buy something', RED)}


def times(rate, rep, kind):
    rows = json.load(open(f'experiments/cp1-normal/rate{rate}-rep{rep}/results.json'))['rows']
    return np.array([took * 1000 for k, _, took, _ in rows if k == kind])


# 1. What normal looks like: every request at 100 per second, all three repeats
fig, ax = plt.subplots(figsize=(10, 4.6))
rng = np.random.default_rng(0)
for i, (kind, (label, color)) in enumerate(KINDS.items()):
    t = np.concatenate([times(100, rep, kind) for rep in (1, 2, 3)])
    ax.scatter(t, i + rng.uniform(-0.28, 0.28, len(t)), s=7, color=color, alpha=0.45, lw=0)
    ax.plot([np.median(t)] * 2, [i - 0.38, i + 0.38], color=INK, lw=2.5)
    ax.text(np.median(t), i - 0.43, f'{np.median(t):.0f} ms', ha='center', va='bottom', weight='bold')
ax.set_xscale('log')
ax.set_xticks([1, 3, 10, 30, 100, 300], ['1', '3', '10', '30', '100', '300'])
ax.set_yticks(range(3), [label for label, _ in KINDS.values()])
ax.tick_params(axis='y', labelcolor=INK)
ax.set_ylim(2.5, -0.75)
ax.set(xlabel='milliseconds (each step is about 3x longer)', title='A normal day: every dot is one customer')
fig.tight_layout()
fig.savefig('docs/media/cp1-normal.png', dpi=150)

# 2. Busier is not slower; dots are the three repeats
fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
for ax, kind, title in ((axes[0], 'browse', 'Look at products'), (axes[1], 'order', 'Buy something')):
    for i, rate in enumerate((50, 100, 400)):
        m = [np.median(times(rate, rep, kind)) for rep in (1, 2, 3)]
        ax.bar(i, np.mean(m), width=0.6, color=KINDS[kind][1])
        ax.scatter([i] * 3, m, color=INK, edgecolor=BG, s=36, zorder=3)
        ax.text(i, max(m) * 1.04, f'{np.mean(m):.1f} ms', ha='center')
    ax.set_xticks(range(3), ['50/s', '100/s', '400/s'])
    ax.set_ylim(0, ax.get_ylim()[1] * 1.08)
    ax.set_title(title, fontsize=13)
axes[0].set_ylabel('median milliseconds')
fig.suptitle('8 times busier, and not slower')
fig.tight_layout()
fig.savefig('docs/media/cp1-load.png', dpi=150)
