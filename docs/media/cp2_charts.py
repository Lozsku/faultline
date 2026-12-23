"""Checkpoint 2 chart, drawn from the saved results: uv run docs/media/cp2_charts.py"""
import json
import matplotlib.pyplot as plt
import numpy as np

BG, INK, DIM, GREY, YELLOW, GREEN = '#0d1117', '#e6edf3', '#8b949e', '#6e7681', '#ffe600', '#00e676'
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'savefig.facecolor': BG, 'text.color': INK,
                     'axes.labelcolor': DIM, 'xtick.color': INK, 'ytick.color': DIM, 'axes.edgecolor': GREY,
                     'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 12})


def median(kind):
    def value(folder):
        return np.median([r[2] * 1000 for r in json.load(open(f'{folder}/results.json'))['rows'] if r[0] == kind])
    return value


def cpu(folder):
    """Milliseconds of processor time per request, both services together."""
    return sum(json.load(open(f'{folder}/cpu.json')).values()) * 1000 / 2000


fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
for ax, value, title in ((axes[0], median('browse'), 'Look at products (median ms)'), (axes[1], median('order'), 'Buy something (median ms)'),
                         (axes[2], cpu, 'Processor time per request (ms)')):
    for i, rate in enumerate((100, 400)):
        for dx, watching, color, label in ((-0.2, 'off', GREEN, 'not watched'), (0.2, 'on', YELLOW, 'watched')):
            v = [value(f'experiments/cp2-cost/{watching}-rate{rate}-rep{rep}') for rep in (1, 2, 3)]
            ax.bar(i + dx, np.mean(v), width=0.36, color=color, label=label if i == 0 else None)
            ax.scatter([i + dx] * 3, v, color=INK, edgecolor=BG, s=32, zorder=3)
            ax.text(i + dx, max(v) * 1.04, f'{np.mean(v):.1f}', ha='center')
    ax.set_xticks([0, 1], ['100/s', '400/s'])
    ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
    ax.set_title(title, fontsize=13)
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, loc='upper center', ncol=2)
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig('docs/media/cp2-cost.png', dpi=150)
