"""
Every figure of the paper, drawn from the saved results in experiments/, in print style: white background, Times-like serif (STIX),
colorblind-safe colors (Okabe-Ito), vector PDF sized for a 6.5-inch text column.

    PYTHONPATH=. uv run paper/figures.py      # writes paper/figures/*.pdf
"""
import importlib.util
import json
from math import sqrt
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams.update({
    'font.family': 'STIXGeneral', 'mathtext.fontset': 'stix', 'font.size': 8.5, 'axes.titlesize': 9,
    'axes.labelsize': 8.5, 'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5, 'legend.fontsize': 7.5,
    'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'xtick.major.size': 3,
    'ytick.major.size': 3, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
    'pdf.fonttype': 42, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.02, 'axes.grid': True,
    'grid.color': '#e3e3e3', 'grid.linewidth': 0.5, 'axes.axisbelow': True, 'lines.linewidth': 1.4,
})
BLUE, ORANGE, GREEN, RED, GRAY = '#0072B2', '#E69F00', '#009E73', '#D55E00', '#8c8c8c'
FULL = 6.5


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), f'experiments/{name}/run.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save(fig, name):
    fig.savefig(f'paper/figures/{name}.pdf')
    plt.close(fig)
    print('saved', name)


def label(ax, text):
    ax.set_title(text, loc='left', fontsize=9, fontweight='bold', pad=4)


def wilson(share, n, z=1.96):
    """95% interval for a share of n"""
    middle, half = (share + z * z / 2 / n) / (1 + z * z / n), z * sqrt(share * (1 - share) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return middle - half, middle + half


first, fresh, innocent = load('cp7-proof'), load('cp7-together'), load('cp9-innocent')
rows, read = first.results(), first.by_hand(first.results())
table, fresh_read = fresh.table(), fresh.table(by_hand=True)

# 1. One live incident ------------------------------------------------------------------------------------------------
folder = next(p.parent for p in Path('experiments/cp8-demo').glob('*/incident.json') if 'read-only' in json.loads(p.read_text())['truth'])
incident, run = (json.loads((folder / f'{n}.json').read_text()) for n in ('incident', 'investigation'))
began = incident['opened'] - next(t['noticed'] for t in json.loads(Path('experiments/cp8-demo/times.json').read_text()) if t['fault'] == 'read-only-db')
x = [p['at'] - began for p in incident['points']]
fig, ax = plt.subplots(figsize=(FULL, 1.75))
ax.plot(x, [100 * (p['pages'].get('/orders') or [None])[0] if p['pages'].get('/orders') else None for p in incident['points']], color=RED, label='purchases')
ax.plot(x, [100 * p['pages']['/products'][0] if '/products' in p['pages'] else None for p in incident['points']], color=BLUE, ls='--', label='product pages')
moments = [(0, 'fault'), (incident['opened'] - began, 'noticed'), (run['started'] - began, 'agent starts'), (run['started'] + run['seconds'] - began, 'agent answers'), (incident['closed'] - began, 'closed')]
for i, (at, name) in enumerate(moments):
    ax.axvline(at, color='black', lw=0.7, ls=':')
    ax.annotate(f'{name}\n{at:.0f} s', (at, 1.02), xycoords=('data', 'axes fraction'), fontsize=7, ha='right' if name in ('fault', 'agent starts') else 'left' if name in ('noticed', 'agent answers') else 'center', va='bottom')
ax.set(xlabel='seconds since the fault', ylabel='requests failing (%)', ylim=(-4, 104), xlim=(-45, x[-1]))
ax.legend(loc='center left')
save(fig, 'incident')

# 2. Every answer -----------------------------------------------------------------------------------------------------
NAMES = [c for c in first.CASES if c not in fresh.NEW and c != 'healthy'] + ['healthy'] + list(fresh.NEW)
fig, (a, b) = plt.subplots(1, 2, figsize=(FULL, 3.3), gridspec_kw={'width_ratios': [9.6, 9.6]}, sharey=True)


def cell(ax, x, y, before, after):
    ax.add_patch(Rectangle((x + 0.06, y - 0.36), 0.88, 0.62, facecolor=BLUE if after else 'white', edgecolor=BLUE if after else RED, lw=0.8))
    if not after:
        ax.plot([x + 0.35, x + 0.65], [y - 0.2, y + 0.1], color=RED, lw=1)
        ax.plot([x + 0.35, x + 0.65], [y + 0.1, y - 0.2], color=RED, lw=1)
    if before != after:
        ax.plot([x + 0.5], [y - 0.05], marker='o', ms=6.5, mfc='none', mec=ORANGE, mew=1.3)


for y, case in enumerate(NAMES):
    for was, now in zip(rows, read):
        if was[0] == case:
            n, who = was[1], was[2]
            cell(a, n - 1 if who == 'rules' else 3.6 + (n - 1) * 2 + (who == 'ai-b'), y, was[3], now[3])
    for was, now in zip(table, fresh_read):
        if was[0] == case:
            for offset, who in ((0, 'rules'), (3.3, 'ai'), (6.6, 'together')):
                cell(b, offset + was[1] - 1, y, was[2][who], now[2][who])
                if who == 'together' and not now[4]:
                    b.plot([offset + was[1] - 0.9, offset + was[1] - 0.1], [y + 0.4] * 2, color='black', lw=1.6, solid_capstyle='butt')
for ax, heads, right in ((a, ((1.5, 'rules'), (6.6, 'agent, two investigations each')), 9.7), (b, ((1.5, 'rules'), (4.8, 'agent'), (8.1, 'rules first')), 9.7)):
    ax.set(xlim=(-0.1, right), ylim=(len(NAMES) - 0.4, -1.5), xticks=[])
    ax.grid(visible=False)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    for at, text in heads:
        ax.text(at, -0.75, text, ha='center', fontsize=7.5)
a.set_yticks(range(len(NAMES)), NAMES)
label(a, '(a) First comparison: 30 incidents')
label(b, '(b) Fresh incidents: 25')
fig.tight_layout(w_pad=1.5)
save(fig, 'answers')

# 3. The score depends on what is scored ------------------------------------------------------------------------------
share = lambda some: sum(some) / len(some)
ai = lambda r: r[2] != 'rules'
left = {'rules': [share([r[3] for r in rows if not ai(r)])] * 2, 'agent': [share([r[3] for r in t if ai(r)]) for t in (rows, read)]}
right = {who: [share([r[2][key] for r in t]) for t in (table, fresh_read)] for who, key in (('rules', 'rules'), ('agent', 'ai'), ('rules first', 'together'))}
fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.0), sharey=True, gridspec_kw={'width_ratios': [2, 3]})
for ax, data, n, title in ((axes[0], left, 30, '(a) First comparison'), (axes[1], right, 25, '(b) Fresh incidents')):
    for i, (who, (by_label, by_reading)) in enumerate(data.items()):
        for dx, v, color, text in ((-0.2, by_label, GRAY, 'scored by label'), (0.2, by_reading, BLUE, 'after reading the explanation')):
            low, high = wilson(v, n)
            ax.bar(i + dx, 100 * v, width=0.36, color=color, label=text if i == 0 else None)
            ax.errorbar(i + dx, 100 * v, yerr=[[100 * (v - low)], [100 * (high - v)]], color='black', lw=0.7, capsize=2)
            ax.text(i + dx, 3, f'{100 * v:.0f}', ha='center', color='white', fontsize=8)
    ax.set_xticks(range(len(data)), data)
    ax.set_ylim(0, 100)
    ax.grid(axis='x', visible=False)
    label(ax, title)
axes[0].set_ylabel('correct (%)')
axes[1].legend(loc='upper center', bbox_to_anchor=(0.2, -0.14), ncol=2)
fig.tight_layout(w_pad=1.5)
save(fig, 'scores')

# 4. Confidence -------------------------------------------------------------------------------------------------------
points = {'rules': [], 'agent': []}
for r in read:
    points['agent' if ai(r) else 'rules'].append((r[5], r[3]))
for case, number, ok, *_ in fresh_read:
    for who, key in (('rules', 'rules'), ('agent', 'ai')):
        saved = json.loads((fresh.HERE / f'{number}-{case}' / key / 'investigation.json').read_text())
        points[who].append((saved['diagnosis']['causes'][0]['confidence'], ok[key]))
fig, axes = plt.subplots(1, 2, figsize=(FULL, 1.9), sharey=True, gridspec_kw={'width_ratios': [9, 4.5]})
for ax, (who, some), title in zip(axes, points.items(), ('(a) Rules, 55 answers', '(b) Agent, 85 answers')):
    levels = sorted({c for c, _ in some})
    for i, level in enumerate(levels):
        good, bad = (sum(c == level and ok == wanted for c, ok in some) for wanted in (True, False))
        ax.bar(i, good, color=BLUE, width=0.7, label='right' if i == 0 else None)
        ax.bar(i, bad, bottom=good, color=RED, width=0.7, hatch='////', edgecolor='white', lw=0, label='wrong' if i == 0 else None)
        ax.text(i, good + bad + 1.5, f'{good}/{good + bad}', ha='center', fontsize=7.5)
    ax.set_xticks(range(len(levels)), [f'{level}%' for level in levels])
    ax.set(xlabel='stated confidence', ylim=(0, 74))
    ax.grid(axis='x', visible=False)
    label(ax, title)
    print(who, 'at least 50% sure:', sum(ok for c, ok in some if c >= 50), 'right of', sum(c >= 50 for c, _ in some), '| below:', sum(ok for c, ok in some if c < 50), 'of', sum(c < 50 for c, _ in some))
axes[0].set_ylabel('answers')
axes[0].axvline(2.5, color='black', lw=0.7, ls=':')
axes[0].text(2.4, 40, 'below 50%:\nthe agent is asked', fontsize=7.5, ha='right')
axes[0].legend(loc='upper right')
fig.tight_layout(w_pad=1.5)
save(fig, 'confidence')

# 5. Is the release to blame? -----------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(FULL, 2.35))
some, y = innocent.table(by_hand=True), 0
for group, title, wrong in ((innocent.INNOCENT, 'innocent release', True), (innocent.GUILTY, 'guilty release', False)):
    mine = [r for r in some if r[0] in group]
    ax.text(-0.3, y - 0.05, title, ha='right', va='center', fontsize=8, fontweight='bold')
    for i, who in enumerate(innocent.WHO):
        ax.text(i * 3.8 + 1.5, y - 0.05, f'blamed {sum(r[3][who] for r in mine)} of {len(mine)}', ha='center', va='center', fontsize=8)
    for case in group:
        y += 1
        ax.text(-0.3, y - 0.05, case, ha='right', va='center', fontsize=7.5)
        for i, who in enumerate(innocent.WHO):
            for n, r in enumerate(r for r in mine if r[0] == case):
                fine = r[3][who] != wrong
                cell(ax, i * 3.8 + n, y, fine, fine)
    y += 1.4
for i, title in enumerate(('rules, before', 'rules, comparing', 'agent, before', 'agent, instructed')):
    ax.text(i * 3.8 + 1.5, -1.05, title, ha='center', fontsize=8)
ax.set(xlim=(-3.2, 14.6), ylim=(y - 0.8, -1.5), xticks=[], yticks=[])
ax.grid(visible=False)
for side in ax.spines.values():
    side.set_visible(False)
save(fig, 'innocent')
