"""Checkpoint 4 chart, drawn from the saved scores: uv run docs/media/cp4_charts.py"""
import json
import matplotlib.pyplot as plt
import numpy as np

BG, INK, DIM, GREY = '#0d1117', '#e6edf3', '#8b949e', '#6e7681'
YELLOW, RED, ORANGE, GREEN = '#ffe600', '#ff1744', '#ff9100', '#00e676'
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'savefig.facecolor': BG, 'text.color': INK,
                     'axes.labelcolor': DIM, 'xtick.color': INK, 'ytick.color': DIM, 'axes.edgecolor': GREY,
                     'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 12})
scores = json.load(open('experiments/cp4-alerts/scores.json'))
WINDOWS = (10, 20, 30, 60)


def bars(ax, items, title):
    """items: (label, color, rule, fault)"""
    for j, (label, color, rule, fault) in enumerate(items):
        for i, window in enumerate(WINDOWS):
            s = scores[f'{rule}, {window} s']
            after = [a for a in s['noticed_after'][fault] if isinstance(a, float)]
            x = i + (j - (len(items) - 1) / 2) * 0.27
            if len(after) < 3:
                left = 'leftover' in s['noticed_after'][fault]
                ax.text(x, 0.3, 'unclear' if left else 'missed', rotation=90, ha='center', va='bottom', color=color)
                continue
            ax.bar(x, np.mean(after), width=0.24, color=color)
            ax.scatter([x] * 3, after, color=INK, edgecolor=BG, s=26, zorder=3)
            if s['false_alarms']:
                ax.text(x, max(after) + 0.5, f"{s['false_alarms']} false\nalarm{'s' * (s['false_alarms'] > 1)}", ha='center', color=RED, fontsize=10)
    for label, color, *_ in items:
        ax.bar(0, 0, color=color, label=label)
    ax.set_xticks(range(4), [f'{w} s' for w in WINDOWS])
    ax.set_ylim(0, 25)
    ax.set_xlabel('history in each look')
    ax.set_title(title, fontsize=13)
    ax.legend(frameon=False, loc='upper left')


fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
bars(axes[0], [('typical request', YELLOW, 'typical (median)', 'slow-database'), ('slowest 5%', GREEN, 'slowest 5%', 'slow-database'),
               ('slowest 1%', ORANGE, 'slowest 1%', 'slow-database')], 'Slow database: which speed should an alert watch?')
bars(axes[1], [('bad deploy', ORANGE, 'failing', 'bad-deploy'), ('payment outage', RED, 'failing', 'payment-outage')], 'More than 5% of requests failing')
axes[0].set_ylabel('seconds until noticed')
fig.tight_layout()
fig.savefig('docs/media/cp4-alerts.png', dpi=150)
