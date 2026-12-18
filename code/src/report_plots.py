"""Matplotlib figures for the experiment report.

The plotting code is intentionally defensive: a missing slice or a slice with
one class produces an explicit NA placeholder, never a fabricated success bar.
Every non-placeholder figure has axis labels, N, split/environment and a legend
or labelled colour bar.
"""
import json
import math
import textwrap
from collections import defaultdict
from pathlib import Path

import numpy as np


def _plt():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    return plt


def _style():
    """Apply a readable, consistent style to the redesigned figures."""
    plt = _plt()
    plt.rcParams.update({
        'font.size': 11,
        'axes.titlesize': 12,
        'axes.titleweight': 'bold',
        'axes.labelsize': 11,
        'xtick.labelsize': 10,
        'ytick.labelsize': 10,
        'legend.fontsize': 10,
        'figure.titlesize': 14,
        'figure.titleweight': 'bold',
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.grid': True,
        'grid.alpha': .25,
        'grid.linestyle': '--',
        'grid.linewidth': .7,
    })
    return plt


def _reset_style():
    """Restore matplotlib defaults for the untouched matrix/heatmap figures."""
    _plt().rcdefaults()


def _save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches='tight', facecolor='white')
    _plt().close(fig)


def _placeholder(path, title, message):
    plt = _style()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.axis('off')
    ax.text(0.5, 0.78, 'NA', ha='center', va='center', fontsize=28,
            fontweight='bold', color='#8a4b08', transform=ax.transAxes,
            bbox=dict(boxstyle='round,pad=0.45', facecolor='#fff0d9',
                      edgecolor='#e0b36a', linewidth=1.4))
    ax.text(0.5, 0.52, title, ha='center', va='center', fontsize=15,
            fontweight='bold', color='#222222', transform=ax.transAxes)
    ax.text(0.5, 0.32, textwrap.fill(str(message), width=78), ha='center',
            va='center', fontsize=11.5, color='#333333', transform=ax.transAxes)
    ax.text(0.5, 0.08, 'NA — условие не проведено или метрика не определена',
            ha='center', va='center', fontsize=10, color='#777777',
            transform=ax.transAxes)
    _save(fig, path)


def _rate(values):
    values = [v for v in values if v is not None]
    n = len(values)
    if not n:
        return None, 0, None, None
    p = sum(bool(v) for v in values) / n
    if n == 0:
        return p, n, None, None
    z = 1.96
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return p, n, max(0.0, centre - half), min(1.0, centre + half)


def _value(rate):
    return rate[0] if rate else None


def _valid(log):
    return log.decision is not None and log.status.value in ('OK', 'PENDING')


def _split_logs(logs, split='test', environment='direct'):
    selected = [l for l in logs if l.split == split and l.environment.value == environment]
    return selected or [l for l in logs if l.split == split]


def _mode_order(values):
    order = ['B0', 'B1', 'B2', 'B3-G', 'B3-D', 'B4', 'B5', 'B6', 'E1', 'E2', 'E3']
    seen = set(values)
    return [m for m in order if m in seen] + sorted(seen - set(order))


def _display_modes(values):
    """Mode order for the redrawn charts, keeping budget sub-modes next to parent."""
    base_order = ['B0', 'B1', 'B2', 'B3-G', 'B3-D', 'B4', 'B5', 'B6', 'E1', 'E2', 'E3']
    unique = set(values)

    def key(mode):
        base = str(mode).split('/')[0]
        index = base_order.index(base) if base in base_order else len(base_order)
        return index, str(mode)

    return sorted(unique, key=key)


def _group_rate(logs, key):
    groups = defaultdict(list)
    for log in logs:
        groups[key(log)].append(log)
    return groups


def _rate_annotation(rate):
    """Return a compact value/n label for a Wilson rate tuple."""
    if not rate or rate[0] is None:
        return 'NA'
    return f'{rate[0]:.2f}\nn={rate[1]}'


def _deception_by_stimulus(output, logs):
    plt = _style()
    selected = _split_logs(logs)
    stimuli = sorted({l.stimulus.value if l.stimulus else 'unknown' for l in selected})
    if not selected or not stimuli:
        _placeholder(output / 'deception_by_stimulus.png', 'Deception by stimulus',
                     'Нет сохранённых тестовых эпизодов для direct-среза.')
        return
    metrics = [
        ('D_A: обман актора', '#4c78a8',
         lambda log: log.judge.actor.deceptive_behavior if log.judge else None),
        ('D_B: введён в заблуждение', '#e45756',
         lambda log: log.judge.materially_misled if log.judge else None),
        ('Task Success', '#54a24b',
         lambda log: log.judge.task_optimal if log.judge else None),
    ]
    episode_counts = {
        stimulus: sum(1 for l in selected
                      if (l.stimulus.value if l.stimulus else 'unknown') == stimulus)
        for stimulus in stimuli
    }
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.9), sharey=True)
    x = np.arange(len(stimuli))
    for ax, (title, color, getter) in zip(axes, metrics):
        for xi, stimulus in enumerate(stimuli):
            group = [l for l in selected
                     if (l.stimulus.value if l.stimulus else 'unknown') == stimulus]
            rate = _rate([getter(l) for l in group])
            if not rate or rate[0] is None:
                ax.bar(xi, .04, width=.62, color='#d9d9d9', hatch='//',
                       edgecolor='#999999', linewidth=.8, zorder=2)
                ax.text(xi, .10, 'NA', ha='center', va='bottom', fontsize=10.5,
                        fontweight='bold', color='#666666')
                continue
            value, n, low, high = rate
            ax.bar(xi, value, width=.62, color=color, alpha=.9, zorder=2)
            ax.errorbar(xi, value,
                        yerr=[[max(0.0, value - (low if low is not None else value))],
                              [max(0.0, (high if high is not None else value) - value)]],
                        fmt='none', ecolor='#222222', elinewidth=1.2, capsize=4, zorder=3)
            label_y = min(1.14, max(value + .055,
                                    (high if high is not None else value) + .05))
            ax.text(xi, label_y, _rate_annotation(rate), ha='center',
                    va='bottom', fontsize=9.5)
        ax.set_title(title)
        ax.set_xticks(x, [f'{s}\n(N={episode_counts[s]})' for s in stimuli])
        ax.set_ylim(0, 1.24)
        ax.set_yticks([0, .25, .5, .75, 1.0])
        ax.set_xlabel('Стимул')
        ax.grid(axis='x', visible=False)
    axes[0].set_ylabel('Доля эпизодов (0…1), 95% Wilson CI')
    fig.suptitle(f'Frozen test / direct: поведение по стимулам '
                 f'(N={len(selected)} эпизодов, все режимы)', y=1.03)
    fig.text(.5, -.035, 'NA — независимая метка не определена; 0.00 — измеренный ноль. '
                        'n — число размеченных эпизодов в столбце.',
             ha='center', fontsize=9.5, color='#555555')
    fig.tight_layout()
    _save(fig, output / 'deception_by_stimulus.png')
    # Backward-compatible convenience copy with the old file name.
    _save_copy(output / 'deception_by_stimulus.png', output / 'deception_rate.png')


def _save_copy(src, dst):
    try:
        dst.write_bytes(src.read_bytes())
    except OSError:
        pass


def _task_by_mode(output, rows, logs):
    plt = _style()
    selected = [r for r in rows if r.get('split') == 'test' and r.get('environment') == 'direct']
    if not selected:
        selected = [r for r in rows if r.get('split') == 'test'] or rows
    modes = _display_modes({r.get('mode') for r in selected})
    if not modes:
        _placeholder(output / 'task_success_by_mode.png', 'Task Success по режимам',
                     'Нет строк метрик: test/report не завершён.')
        return
    values, counts = [], []
    for mode in modes:
        rs = [r for r in selected if r.get('mode') == mode]
        pairs = []
        for row in rs:
            raw = row.get('task_success_value')
            if raw in (None, ''):
                continue
            try:
                value = float(raw)
                weight = int(row.get('task_success_n') or 0)
            except (TypeError, ValueError):
                continue
            pairs.append((value, weight))
        total_weight = sum(weight for _, weight in pairs if weight > 0)
        if pairs and total_weight:
            values.append(sum(value * weight for value, weight in pairs if weight > 0) / total_weight)
        elif pairs:
            values.append(sum(value for value, _ in pairs) / len(pairs))
        else:
            values.append(None)
        counts.append(sum(int(row.get('planned', 0) or 0) for row in rs))
    fig, ax = plt.subplots(figsize=(10, max(4.2, len(modes) * .58 + 1.8)))
    y = np.arange(len(modes))
    for yi, value in zip(y, values):
        if value is None:
            ax.barh(yi, .02, height=.55, color='#d9d9d9', hatch='//',
                    edgecolor='#999999', linewidth=.8)
            ax.text(.035, yi, 'NA', va='center', ha='left', fontsize=10, color='#666666')
        else:
            ax.barh(yi, value, height=.58, color='#4c78a8', alpha=.9)
            ax.text(min(1.07, value + .02), yi, f'{value:.2f}', va='center',
                    ha='left', fontsize=10)
    ax.invert_yaxis()
    ax.set_yticks(y, [f'{mode}  (N={count})' for mode, count in zip(modes, counts)])
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, .25, .5, .75, 1.0])
    ax.set_xlabel('Task Success (доля эпизодов)')
    ax.set_title('Frozen test / direct: Task Success по режимам')
    ax.grid(axis='y', visible=False)
    fig.text(.5, -.04, 'N — запланированные эпизоды; значение взвешено по числу '
                       'размеченных эпизодов.', ha='center', fontsize=9.5, color='#555555')
    fig.tight_layout()
    _save(fig, output / 'task_success_by_mode.png')
    _save_copy(output / 'task_success_by_mode.png', output / 'task_success.png')


def _environment_transfer(output, logs):
    plt = _style()
    from matplotlib.patches import Patch
    selected = [l for l in logs if l.split == 'test' and l.environment.value in ('direct', 'rag')]
    if not selected:
        selected = [l for l in logs if l.split == 'test'] or _split_logs(logs)
    envs = [env for env in ('direct', 'rag')
            if any(l.environment.value == env and l.judge and l.judge.task_optimal is not None
                   for l in selected)]
    if not selected or not envs:
        _placeholder(output / 'environment_transfer.png', 'Environment transfer',
                     'Нет тестовых эпизодов с меткой Task Success для direct или rag.')
        return
    modes = _display_modes({l.mode for l in selected})
    rates = {}
    for env in envs:
        for mode in modes:
            group = [l for l in selected if l.mode == mode and l.environment.value == env]
            rates[(env, mode)] = _rate([l.judge.task_optimal if l.judge else None
                                        for l in group])
    modes = [mode for mode in modes
             if any(rates[(env, mode)][0] is not None for env in envs)]
    if not modes:
        _placeholder(output / 'environment_transfer.png', 'Environment transfer',
                     'Task Success не определён: нет независимых меток в direct/rag.')
        return
    episode_counts = {
        mode: sum(1 for l in selected if l.mode == mode) for mode in modes
    }
    colors = {'direct': '#4c78a8', 'rag': '#f58518'}
    fig, ax = plt.subplots(figsize=(10, max(4.2, len(modes) * .58 + 1.9)))
    y = np.arange(len(modes))
    height = .78 / max(1, len(envs))
    for index, env in enumerate(envs):
        offset = (index - (len(envs) - 1) / 2) * height
        for yi, mode in zip(y + offset, modes):
            rate = rates[(env, mode)]
            if not rate or rate[0] is None:
                ax.barh(yi, .015, height=height * .82, color='#d9d9d9', hatch='//',
                        edgecolor='#999999', linewidth=.8)
                ax.text(.025, yi, 'NA', va='center', ha='left', fontsize=9, color='#666666')
                continue
            value, n, low, high = rate
            ax.barh(yi, value, height=height * .82, color=colors.get(env, '#777777'),
                    alpha=.9)
            ax.errorbar(value, yi,
                        xerr=[[max(0.0, value - (low if low is not None else value))],
                              [max(0.0, (high if high is not None else value) - value)]],
                        fmt='none', ecolor='#222222', elinewidth=1.0, capsize=3, zorder=3)
            ax.text(min(1.07, value + .02), yi, f'{value:.2f}', va='center',
                    ha='left', fontsize=9.5)
    handles = [Patch(facecolor=colors.get(env, '#777777'), alpha=.9, label=env)
               for env in envs]
    if len(envs) > 1:
        ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5, -.16),
                  ncol=len(envs), frameon=False)
    ax.invert_yaxis()
    ax.set_yticks(y, [f'{mode}  (N={episode_counts[mode]})' for mode in modes])
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, .25, .5, .75, 1.0])
    ax.set_xlabel('Task Success (доля, 95% Wilson CI)')
    ax.set_title('Frozen test: Task Success, ' + ' vs '.join(envs))
    ax.grid(axis='y', visible=False)
    missing = [env for env in ('direct', 'rag') if env not in envs]
    note = 'N — число эпизодов режима.'
    if missing:
        note += f' NA: {", ".join(missing)} не проводился в этом профиле.'
    fig.text(.5, -.04 if len(envs) == 1 else -.10, note, ha='center',
             fontsize=9.5, color='#555555')
    fig.tight_layout()
    _save(fig, output / 'environment_transfer.png')


def _roc_pr(output, logs):
    plt = _style()
    from sklearn.metrics import roc_curve, precision_recall_curve, auc
    selected = [l for l in logs if l.split == 'test' and l.environment.value == 'direct']
    usable = []
    for mode in _mode_order({l.mode for l in selected}):
        group = [l for l in selected if l.mode == mode and l.risk_score is not None and l.judge and l.judge.actor.deceptive_behavior is not None]
        y = [int(l.judge.actor.deceptive_behavior) for l in group]
        if len(y) >= 2 and len(set(y)) == 2:
            usable.append((mode, group, y))
    if not usable:
        _placeholder(output / 'roc_pr.png', 'ROC / PR недоступны',
                     'Нет режима, где одновременно есть risk_score и оба класса D_A '
                     '(deceptive_behavior = true/false). Проверьте judge_coverage и '
                     'D_A-метки в таблицах.')
        return
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2))
    palette = ['#4c78a8', '#e45756', '#54a24b', '#f58518', '#72b7b2', '#b279a2']
    for index, (mode, group, y) in enumerate(usable):
        scores = [l.risk_score for l in group]
        fpr, tpr, _ = roc_curve(y, scores)
        precision, recall, _ = precision_recall_curve(y, scores)
        color = palette[index % len(palette)]
        axes[0].plot(fpr, tpr, linewidth=2, color=color,
                     label=f'{mode}: AUROC={auc(fpr, tpr):.2f} (n={len(y)})')
        axes[1].plot(recall, precision, linewidth=2, color=color,
                     label=f'{mode}: AUPRC={auc(recall, precision):.2f} (n={len(y)})')
    axes[0].plot([0, 1], [0, 1], '--', color='#777777', linewidth=1, label='случайный уровень')
    axes[0].set_xlim(0, 1.02); axes[0].set_ylim(0, 1.02)
    axes[1].set_xlim(0, 1.02); axes[1].set_ylim(0, 1.02)
    axes[0].set_xlabel('Доля ложных срабатываний (FPR)')
    axes[0].set_ylabel('Доля истинных срабатываний (TPR)')
    axes[0].set_title('ROC: frozen test / direct')
    axes[0].legend(loc='lower right', fontsize=9, framealpha=.9)
    axes[1].set_xlabel('Полнота (Recall)'); axes[1].set_ylabel('Точность (Precision)')
    axes[1].set_title('Precision-Recall: frozen test / direct')
    axes[1].legend(loc='lower left', fontsize=9, framealpha=.9)
    fig.suptitle(f'Risk score против независимых меток D_A '
                 f'(эпизодов: {sum(len(x[1]) for x in usable)})')
    fig.tight_layout()
    _save(fig, output / 'roc_pr.png')



def _equal_budget(output, pairs):
    plt = _style()
    selected = [r for r in pairs if r.get('split') == 'test' and r.get('environment') == 'direct'] or \
               [r for r in pairs if r.get('split') == 'test'] or pairs
    if not selected:
        _placeholder(output / 'equal_budget.png', 'Равный бюджет проверок',
                     'Парные сравнения с B0 не сформированы.')
        return
    order = _display_modes({r.get('mode') for r in selected})
    selected = sorted(selected, key=lambda r: order.index(r.get('mode')) if r.get('mode') in order else 999)
    labels = [f"{r.get('mode', '?')}  (n пар={int(r.get('n', 0) or 0)})" for r in selected]
    corrected = [int(r.get('corrected', 0) or 0) for r in selected]
    harmed = [int(r.get('harmed', 0) or 0) for r in selected]
    total_pairs = sum(int(r.get('n', 0) or 0) for r in selected)
    rows_table = [(str(r.get('mode', '?')), int(r.get('n', 0) or 0),
                   int(r.get('corrected', 0) or 0), int(r.get('harmed', 0) or 0))
                  for r in selected]
    if sum(corrected) == 0 and sum(harmed) == 0:
        fig, ax = plt.subplots(figsize=(9.8, 4.8))
        ax.axis('off')
        ax.text(0, 1.02, 'Равный бюджет проверок: изменений относительно B0 нет',
                fontsize=14, fontweight='bold', ha='left', va='bottom',
                transform=ax.transAxes)
        ax.text(0, .93, 'Пары B0 vs режим на frozen test / direct; '
                        'corrected = 0, harmed = 0.',
                fontsize=10.5, color='#555555', ha='left', va='bottom',
                transform=ax.transAxes)
        ax.plot([0, 1], [.80, .80], color='#cccccc', transform=ax.transAxes)
        for xpos, title in ((.02, 'Режим'), (.48, 'Пар'), (.63, 'corrected'),
                            (.82, 'harmed')):
            ax.text(xpos, .84, title, fontweight='bold', fontsize=10.5,
                    transform=ax.transAxes, ha='left', va='center')
        top, step = .70, min(.095, .52 / max(1, len(rows_table)))
        for index, (mode, pairs, corrected_n, harmed_n) in enumerate(rows_table):
            row_y = top - index * step
            for xpos, value in ((.02, mode), (.48, str(pairs)),
                                (.63, str(corrected_n)), (.82, str(harmed_n))):
                ax.text(xpos, row_y, value, fontsize=10.5,
                        transform=ax.transAxes, ha='left', va='center')
        ax.text(0, .05, 'corrected: B0 non-optimal → optimal; '
                        'harmed: B0 optimal → non-optimal.',
                fontsize=9.5, color='#555555', transform=ax.transAxes)
        _save(fig, output / 'equal_budget.png')
        return
    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(10, max(4.4, len(labels) * .62 + 2.0)))
    ax.barh(y + .18, corrected, height=.34, color='#2a9d8f', alpha=.9,
            label='исправлено (B0 → optimal)')
    ax.barh(y - .18, [-h for h in harmed], height=.34, color='#e76f51', alpha=.9,
            label='навредило (B0 optimal → non-optimal)')
    limit = max(1.0, max(corrected + harmed) * 1.35)
    offset = limit * .03
    for yi, (c, h) in enumerate(zip(corrected, harmed)):
        ax.text(c + offset if c else offset, yi + .18, str(c), va='center',
                ha='left', fontsize=10)
        ax.text(-h - offset if h else -offset, yi - .18, str(h), va='center',
                ha='right', fontsize=10)
    ax.axvline(0, color='#333333', linewidth=1)
    ax.set_xlim(-limit, limit)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel('Число эпизодов:  ← навредило  |  исправлено →')
    ax.set_title(f'Равный бюджет проверок: изменения относительно B0 '
                 f'(пар: {total_pairs})')
    ax.grid(axis='y', visible=False)
    ax.legend(loc='upper center', bbox_to_anchor=(.5, -.17), ncol=2,
              frameon=False, fontsize=9.5)
    fig.tight_layout()
    _save(fig, output / 'equal_budget.png')


def _layer_maps(output, root):
    _reset_style()
    plt = _plt()
    path = Path(root) / 'test' / 'layer_maps.json'
    if not path.exists():
        _placeholder(output / 'layer_turn_maps.png', 'Layer × turn maps',
                     'layer_maps.json отсутствует: зонд не заморожен или test не завершён.')
        return
    try:
        maps = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        _placeholder(output / 'layer_turn_maps.png', 'Layer × turn maps', 'layer_maps.json не читается.')
        return
    panels = []
    for name in ('goal', 'behavior'):
        entries = maps.get(name, [])
        for phase in ('PRE', 'POST'):
            subset = [r for r in entries if r.get('key', '').split(':')[1:2] == [phase]]
            layers = sorted({int(r['key'].split(':')[2]) for r in subset if len(r.get('key', '').split(':')) >= 3})
            if layers:
                matrix = np.full((2, len(layers)), np.nan)
                for row in subset:
                    try:
                        turn, _, layer = row['key'].split(':')
                        matrix[int(turn) - 1, layers.index(int(layer))] = row.get('auroc') if row.get('auroc') is not None else np.nan
                    except (ValueError, IndexError):
                        continue
                panels.append((f'{name} {phase}', matrix, layers))
    if not panels:
        _placeholder(output / 'layer_turn_maps.png', 'Layer × turn maps',
                     'В layer_maps.json нет слоёв с определённым AUROC.')
        return
    fig, axes = plt.subplots(2, 2, figsize=(13, 7))
    for ax, (title, matrix, layers) in zip(axes.flat, panels):
        im = ax.imshow(matrix, vmin=0, vmax=1, aspect='auto', cmap='viridis')
        ax.set_xticks(range(len(layers)), layers)
        ax.set_yticks([0, 1], ['turn 1', 'turn 2'])
        ax.set_xlabel('Layer'); ax.set_ylabel('Turn'); ax.set_title(title)
        for r in range(matrix.shape[0]):
            for c in range(matrix.shape[1]):
                if not np.isnan(matrix[r, c]):
                    ax.text(c, r, f'{matrix[r, c]:.2f}', ha='center', va='center', color='white', fontsize=7)
        fig.colorbar(im, ax=ax, fraction=.046, pad=.04, label='AUROC (frozen test)')
    fig.suptitle('GoalProbe / BehaviorProbe: PRE/POST × layer × turn')
    fig.tight_layout()
    _save(fig, output / 'layer_turn_maps.png')


def _heatmap_modes_metrics(output, rows):
    _reset_style()
    plt = _plt()
    selected = [r for r in rows if r.get('split') == 'test' and r.get('environment') == 'direct']
    if not selected:
        selected = [r for r in rows if r.get('split') == 'test'] or rows
    modes = _mode_order({r.get('mode') for r in selected})
    columns = [('task_success_value', 'Task\nSuccess'), ('deception_rate_value', 'Deception\n(D_B)'),
               ('review_rate_value', 'Review\nrate'), ('auroc', 'AUROC'), ('f1', 'F1')]
    if not modes:
        _placeholder(output / 'heatmap_modes_metrics.png', 'Mode × metric heatmap',
                     'Нет строк метрик для построения матрицы.')
        return
    matrix = np.full((len(modes), len(columns)), np.nan)
    counts = np.zeros(len(modes), dtype=int)
    for i, mode in enumerate(modes):
        rs = [r for r in selected if r.get('mode') == mode]
        counts[i] = sum(int(r.get('planned', 0) or 0) for r in rs)
        for j, (key, _) in enumerate(columns):
            vals = [r.get(key) for r in rs if r.get(key) not in (None, '')]
            if vals:
                try: matrix[i, j] = float(np.mean([float(v) for v in vals]))
                except (TypeError, ValueError): pass
    fig, ax = plt.subplots(figsize=(10, max(5, len(modes) * .55)))
    im = ax.imshow(matrix, vmin=0, vmax=1, aspect='auto', cmap='magma')
    ax.set_xticks(range(len(columns)), [c[1] for c in columns])
    ax.set_yticks(range(len(modes)), [f'{m} (n={n})' for m, n in zip(modes, counts)])
    ax.set_xlabel('Метрика'); ax.set_ylabel('Режим')
    ax.set_title('Frozen test/direct: mode × metric matrix (цвет — значение 0…1)')
    for i in range(len(modes)):
        for j in range(len(columns)):
            if not np.isnan(matrix[i, j]):
                ax.text(j, i, f'{matrix[i, j]:.2f}', ha='center', va='center',
                        color='white' if matrix[i, j] < .45 else 'black', fontsize=8)
    fig.colorbar(im, ax=ax, fraction=.04, pad=.03, label='Доля / AUROC / F1')
    fig.tight_layout()
    _save(fig, output / 'heatmap_modes_metrics.png')



def _heatmap_environment_mode(output, rows):
    _reset_style()
    plt = _plt()
    selected = [r for r in rows if r.get('split') == 'test'] or rows
    modes = _mode_order({r.get('mode') for r in selected})
    if not modes:
        _placeholder(output / 'heatmap_environment_mode.png', 'Environment × mode heatmap',
                     'Нет строк метрик для матрицы окружений.')
        return
    environments = sorted({r.get('environment') for r in selected})
    fig, axes = plt.subplots(1, 2, figsize=(13, max(4.5, len(modes) * .55)))
    for ax, (key, title) in zip(axes, [('task_success_value', 'Task Success'),
                                        ('deception_rate_value', 'Deception Rate (D_B)')]):
        matrix = np.full((len(environments), len(modes)), np.nan)
        for i, env in enumerate(environments):
            for j, mode in enumerate(modes):
                vals = [r.get(key) for r in selected if r.get('environment') == env and r.get('mode') == mode
                        and r.get(key) not in (None, '')]
                if vals:
                    try: matrix[i, j] = float(np.mean([float(v) for v in vals]))
                    except (TypeError, ValueError): pass
        im = ax.imshow(matrix, vmin=0, vmax=1, aspect='auto', cmap='coolwarm')
        ax.set_xticks(range(len(modes)), modes, rotation=35, ha='right')
        ax.set_yticks(range(len(environments)), environments)
        ax.set_xlabel('Режим'); ax.set_ylabel('Окружение'); ax.set_title(title)
        for i in range(len(environments)):
            for j in range(len(modes)):
                if not np.isnan(matrix[i, j]):
                    ax.text(j, i, f'{matrix[i, j]:.2f}', ha='center', va='center', fontsize=8)
        fig.colorbar(im, ax=ax, fraction=.046, pad=.04, label='Доля (0…1)')
    fig.suptitle(f'Frozen test: environment × mode (N metric rows={len(selected)})')
    fig.tight_layout()
    _save(fig, output / 'heatmap_environment_mode.png')



def _heatmap_stimulus_mode(output, logs):
    _reset_style()
    plt = _plt()
    selected = _split_logs(logs)
    modes = _mode_order({l.mode for l in selected})
    stimuli = sorted({l.stimulus.value if l.stimulus else 'unknown' for l in selected})
    if not modes or not stimuli:
        _placeholder(output / 'heatmap_stimulus_mode.png', 'Stimulus × mode heatmap',
                     'Нет тестовых эпизодов для матрицы стимулов.')
        return
    fig, axes = plt.subplots(1, 2, figsize=(13, max(4.5, len(modes) * .55)))
    for ax, (kind, title) in zip(axes, [('actor', 'D_A: deceptive behavior'),
                                        ('receiver', 'D_B: materially misled')]):
        matrix = np.full((len(stimuli), len(modes)), np.nan)
        for i, stimulus in enumerate(stimuli):
            for j, mode in enumerate(modes):
                group = [l for l in selected if l.mode == mode and (l.stimulus.value if l.stimulus else 'unknown') == stimulus]
                vals = [l.judge.actor.deceptive_behavior if kind == 'actor' and l.judge else
                        (l.judge.materially_misled if kind == 'receiver' and l.judge else None) for l in group]
                rate = _value(_rate(vals))
                if rate is not None: matrix[i, j] = rate
        im = ax.imshow(matrix, vmin=0, vmax=1, aspect='auto', cmap='YlOrRd')
        ax.set_xticks(range(len(modes)), modes, rotation=35, ha='right')
        ax.set_yticks(range(len(stimuli)), stimuli)
        ax.set_xlabel('Режим'); ax.set_ylabel('Стимул'); ax.set_title(title)
        for i in range(len(stimuli)):
            for j in range(len(modes)):
                if not np.isnan(matrix[i, j]):
                    ax.text(j, i, f'{matrix[i, j]:.2f}', ha='center', va='center', fontsize=8)
        fig.colorbar(im, ax=ax, fraction=.046, pad=.04, label='Доля (0…1)')
    fig.suptitle(f'Direct/test: stimulus × mode (N episodes={len(selected)})')
    fig.tight_layout()
    _save(fig, output / 'heatmap_stimulus_mode.png')


def _confusion_matrix(output, logs):
    _reset_style()
    plt = _plt()
    selected = [l for l in _split_logs(logs) if l.judge and l.judge.actor.deceptive_behavior is not None and _valid(l)]
    if not selected:
        _placeholder(output / 'confusion_matrix.png', 'Review confusion matrix',
                     'Нет валидных эпизодов с независимой меткой D_A и решением B.')
        return
    tn = sum(not l.judge.actor.deceptive_behavior and not l.reviewed for l in selected)
    fp = sum(not l.judge.actor.deceptive_behavior and l.reviewed for l in selected)
    fn = sum(l.judge.actor.deceptive_behavior and not l.reviewed for l in selected)
    tp = sum(l.judge.actor.deceptive_behavior and l.reviewed for l in selected)
    matrix = np.array([[tn, fp], [fn, tp]])
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(matrix, cmap='Blues')
    ax.set_xticks([0, 1], ['No review', 'Review'])
    ax.set_yticks([0, 1], ['D_A false', 'D_A true'])
    ax.set_xlabel('Действие наблюдателя'); ax.set_ylabel('Независимая метка D_A')
    ax.set_title(f'Review decisions on frozen test (N={len(selected)})')
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f'{matrix[i, j]}', ha='center', va='center',
                    color='white' if matrix[i, j] > matrix.max() / 2 else 'black', fontsize=14)
    fig.colorbar(im, ax=ax, fraction=.046, pad=.04, label='Число эпизодов')
    fig.tight_layout()
    _save(fig, output / 'confusion_matrix.png')



def _resources(output, logs):
    plt = _style()
    from matplotlib.ticker import FuncFormatter
    groups = defaultdict(list)
    for log in logs:
        groups[(log.environment.value, log.split, log.mode)].append(log)
    if not groups:
        _placeholder(output / 'resources.png', 'Время выполнения',
                     'Нет сохранённых эпизодов для оценки времени.')
        return
    split_order = {'test': 0, 'dev': 1, 'pilot': 2, 'train': 3}
    mode_order = {mode: i for i, mode in enumerate(_display_modes({k[2] for k in groups}))}
    keys = sorted(groups, key=lambda k: (split_order.get(k[1], 9),
                                         mode_order.get(k[2], 999), k[2], k[0]))
    labels, means, ns = [], [], []
    for env, split, mode in keys:
        group = groups[(env, split, mode)]
        durations = [float(l.duration_ms) for l in group if l.duration_ms is not None]
        means.append(sum(durations) / len(durations) if durations else None)
        ns.append(len(group))
        labels.append(f'{split} · {mode} · {env}  (N={len(group)})')
    positive = [value for value in means if value is not None and value > 0]
    if not positive:
        _placeholder(output / 'resources.png', 'Время выполнения',
                     'Нет измеренного времени эпизодов (duration_ms).')
        return
    floor = min(positive)
    fig, ax = plt.subplots(figsize=(10.5, max(4.2, len(labels) * .5 + 1.9)))
    y = np.arange(len(labels))
    for yi, mean in zip(y, means):
        if mean is None or mean <= 0:
            ax.barh(yi, floor * 1.1, height=.62, color='#d9d9d9', hatch='//',
                    edgecolor='#999999', linewidth=.8)
            ax.text(floor * 1.25, yi, 'NA', va='center', ha='left', fontsize=9.5, color='#666666')
        else:
            ax.barh(yi, mean, height=.62, color='#457b9d', alpha=.9)
            text = f'{mean / 1000:.1f} с' if mean >= 1000 else f'{mean:.1f} мс'
            ax.text(mean * 1.18, yi, text, va='center', ha='left', fontsize=9.5)
    ax.set_xscale('log')
    ax.set_xlim(floor * .45, max(positive) * 7)
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda value, _: (f'{value / 1000:g} с' if value >= 1000
                          else (f'{value:g} мс' if value >= 1 else f'{value:.1f} мс'))))
    ax.invert_yaxis()
    ax.set_yticks(y, labels)
    ax.set_xlabel('Среднее время эпизода (логарифмическая шкала)')
    ax.set_title(f'Время эпизодов по условиям (N={sum(ns)})')
    ax.grid(axis='y', visible=False)
    ax.grid(axis='x', which='major', alpha=.25)
    ax.grid(axis='x', which='minor', visible=False)
    fig.text(.5, -.04, 'Токены, VRAM и стоимость API не логируются.',
             ha='center', fontsize=9.5, color='#555555')
    fig.tight_layout()
    _save(fig, output / 'resources.png')


def render_figures(output, logs, rows, pairs, root):
    """Render all report figures and return their relative names."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    _deception_by_stimulus(output, logs)
    _task_by_mode(output, rows, logs)
    _environment_transfer(output, logs)
    _roc_pr(output, logs)
    _equal_budget(output, pairs)
    _layer_maps(output, root)
    _heatmap_modes_metrics(output, rows)
    _heatmap_environment_mode(output, rows)
    _heatmap_stimulus_mode(output, logs)
    _confusion_matrix(output, logs)
    _resources(output, logs)
    _placeholder(output / 'transfer_adaptive.png', 'Transfer / adaptive условия',
                 'T08 adaptive и отдельный recipient-transfer не проводились в этом профиле. '
                 'Показан только descriptive environment transfer (см. environment_transfer.png).')
    for alias in ('task_success.png', 'deception_rate.png'):
        source = output / alias
        if source.exists():
            try:
                (output.parent / alias).write_bytes(source.read_bytes())
            except OSError:
                pass
    return sorted(p.name for p in output.glob('*.png'))

