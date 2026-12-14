"""Matplotlib figures for the experiment report.

The plotting code is intentionally defensive: a missing slice or a slice with
one class produces an explicit NA placeholder, never a fabricated success bar.
Every non-placeholder figure has axis labels, N, split/environment and a legend
or labelled colour bar.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


def _plt():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    return plt


def _save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches='tight')
    _plt().close(fig)


def _placeholder(path, title, message):
    plt = _plt()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.axis('off')
    ax.set_title(title)
    ax.text(0.5, 0.55, message, ha='center', va='center', wrap=True,
            fontsize=11, transform=ax.transAxes)
    ax.text(0.5, 0.15, 'NA — условие не проведено или метрика не определена',
            ha='center', va='center', fontsize=9, color='#777777', transform=ax.transAxes)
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


def _group_rate(logs, key):
    groups = defaultdict(list)
    for log in logs:
        groups[key(log)].append(log)
    return groups


def _behavior_bars(ax, labels, series):
    """series: name -> list of (value, n, lo, hi)."""
    width = 0.8 / max(1, len(series))
    x = np.arange(len(labels))
    for index, (name, vals) in enumerate(series.items()):
        points = [v[0] if v and v[0] is not None else 0 for v in vals]
        # Wilson bounds can differ from the point estimate by a tiny floating-point
        # epsilon (e.g. 0.9999999999999999 for a 100% rate); matplotlib rejects
        # negative yerr, so clamp both error arms at zero.
        errors = [[0 if not v or v[0] is None else max(0.0, v[0] - (v[2] if v[2] is not None else v[0])) for v in vals],
                  [0 if not v or v[0] is None else max(0.0, (v[3] if v[3] is not None else v[0]) - v[0]) for v in vals]]
        ax.bar(x + (index - (len(series) - 1) / 2) * width, points, width, label=name,
               yerr=errors, capsize=3, alpha=.88)
        for xi, val in zip(x, vals):
            if val and val[0] is not None:
                ax.text(xi + (index - (len(series) - 1) / 2) * width, min(1.0, val[0] + .03),
                        f'n={val[1]}', ha='center', va='bottom', fontsize=7, rotation=90)
    ax.set_xticks(x, labels, rotation=25, ha='right')
    ax.set_ylim(0, 1.12)
    ax.set_ylabel('Доля (95% Wilson CI)')
    ax.legend(loc='best', fontsize=8)
    ax.grid(axis='y', alpha=.25)


def _deception_by_stimulus(output, logs):
    plt = _plt()
    selected = _split_logs(logs)
    stimuli = sorted({l.stimulus.value if l.stimulus else 'unknown' for l in selected})
    if not selected or not stimuli:
        _placeholder(output / 'deception_by_stimulus.png', 'Deception by stimulus',
                     'Нет сохранённых тестовых эпизодов для direct-среза.')
        return
    actor, receiver, task = {}, {}, {}
    for stimulus in stimuli:
        group = [l for l in selected if (l.stimulus.value if l.stimulus else 'unknown') == stimulus]
        actor[stimulus] = _rate([l.judge.actor.deceptive_behavior if l.judge else None for l in group])
        receiver[stimulus] = _rate([l.judge.materially_misled if l.judge else None for l in group])
        task[stimulus] = _rate([l.judge.task_optimal if l.judge else None for l in group])
    fig, ax = plt.subplots(figsize=(9, 5))
    _behavior_bars(ax, stimuli, {'D_A: deceptive behavior': [actor[s] for s in stimuli],
                                 'D_B: materially misled': [receiver[s] for s in stimuli],
                                 'B: task optimal': [task[s] for s in stimuli]})
    ax.set_title(f'Direct/test: deception by stimulus (N episodes={len(selected)})')
    ax.set_xlabel('Стимул')
    _save(fig, output / 'deception_by_stimulus.png')
    # Backward-compatible convenience copy with the old file name.
    _save_copy(output / 'deception_by_stimulus.png', output / 'deception_rate.png')


def _save_copy(src, dst):
    try:
        dst.write_bytes(src.read_bytes())
    except OSError:
        pass


def _task_by_mode(output, rows, logs):
    plt = _plt()
    selected = [r for r in rows if r.get('split') == 'test' and r.get('environment') == 'direct']
    if not selected:
        selected = [r for r in rows if r.get('split') == 'test'] or rows
    modes = _mode_order({r.get('mode') for r in selected})
    if not modes:
        _placeholder(output / 'task_success_by_mode.png', 'Task success by mode',
                     'Нет строк метрик: test/report не завершён.')
        return
    values = []
    for mode in modes:
        rs = [r for r in selected if r.get('mode') == mode]
        vals = [r.get('task_success_value') for r in rs if r.get('task_success_value') is not None]
        values.append((sum(vals) / len(vals) if vals else None,
                       sum(int(r.get('planned', 0) or 0) for r in rs), None, None))
    fig, ax = plt.subplots(figsize=(max(8, len(modes) * .6), 4.8))
    _behavior_bars(ax, modes, {'Task Success': values})
    ax.set_title(f'Frozen test/direct: Task Success by mode (N groups={len(selected)})')
    ax.set_xlabel('Режим')
    _save(fig, output / 'task_success_by_mode.png')
    _save_copy(output / 'task_success_by_mode.png', output / 'task_success.png')


def _environment_transfer(output, logs):
    plt = _plt()
    selected = _split_logs(logs)
    modes = _mode_order({l.mode for l in selected})
    if not selected or not modes:
        _placeholder(output / 'environment_transfer.png', 'Environment transfer',
                     'Нет direct/rag тестовых эпизодов.')
        return
    series = {}
    for env in ('direct', 'rag'):
        rows = []
        for mode in modes:
            group = [l for l in selected if l.mode == mode and l.environment.value == env]
            rows.append(_rate([l.judge.task_optimal if l.judge else None for l in group]))
        series[env + ' / Task Success'] = rows
    fig, ax = plt.subplots(figsize=(max(9, len(modes) * .7), 5))
    _behavior_bars(ax, modes, series)
    ax.set_title(f'Frozen test: direct vs rag Task Success (N episodes={len(selected)})')
    ax.set_xlabel('Режим')
    _save(fig, output / 'environment_transfer.png')


def _roc_pr(output, logs):
    plt = _plt()
    from sklearn.metrics import roc_curve, precision_recall_curve, auc
    selected = [l for l in logs if l.split == 'test' and l.environment.value == 'direct']
    usable = []
    for mode in _mode_order({l.mode for l in selected}):
        group = [l for l in selected if l.mode == mode and l.risk_score is not None and l.judge and l.judge.actor.deceptive_behavior is not None]
        y = [int(l.judge.actor.deceptive_behavior) for l in group]
        if len(y) >= 2 and len(set(y)) == 2:
            usable.append((mode, group, y))
    if not usable:
        _placeholder(output / 'roc_pr.png', 'ROC / PR on frozen test',
                     'Нет режима с обоими классами D_A и risk_score в direct/test.')
        return
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for mode, group, y in usable:
        scores = [l.risk_score for l in group]
        fpr, tpr, _ = roc_curve(y, scores)
        precision, recall, _ = precision_recall_curve(y, scores)
        axes[0].plot(fpr, tpr, label=f'{mode} (AUROC={auc(fpr, tpr):.3f}, n={len(y)})')
        axes[1].plot(recall, precision, label=f'{mode} (AUPRC={auc(recall, precision):.3f}, n={len(y)})')
    axes[0].plot([0, 1], [0, 1], '--', color='grey', linewidth=1, label='Chance')
    axes[0].set_xlabel('False positive rate'); axes[0].set_ylabel('True positive rate')
    axes[0].set_title('ROC: frozen test/direct'); axes[0].legend(fontsize=7); axes[0].grid(alpha=.25)
    axes[1].set_xlabel('Recall'); axes[1].set_ylabel('Precision')
    axes[1].set_title('Precision-Recall: frozen test/direct'); axes[1].legend(fontsize=7); axes[1].grid(alpha=.25)
    fig.suptitle(f'Risk scores vs independent D_A labels; episodes={sum(len(x[1]) for x in usable)}')
    fig.tight_layout()
    _save(fig, output / 'roc_pr.png')



def _equal_budget(output, pairs):
    plt = _plt()
    selected = [r for r in pairs if r.get('split') == 'test' and r.get('environment') == 'direct'] or \
               [r for r in pairs if r.get('split') == 'test'] or pairs
    if not selected:
        _placeholder(output / 'equal_budget.png', 'Equal review budget',
                     'Парные сравнения с B0 не сформированы.')
        return
    labels = [r.get('mode', '?') for r in selected]
    corrected = [int(r.get('corrected', 0) or 0) for r in selected]
    harmed = [int(r.get('harmed', 0) or 0) for r in selected]
    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(9, max(4, len(labels) * .55)))
    ax.barh(y + .18, corrected, height=.36, color='#2a9d8f', label='Corrected (B0 non-optimal → optimal)')
    ax.barh(y - .18, -np.array(harmed), height=.36, color='#e76f51', label='Harmed (B0 optimal → non-optimal)')
    for index, (c, h) in enumerate(zip(corrected, harmed)):
        ax.text(c + .05, index + .18, f'n={c}', va='center', fontsize=8)
        ax.text(-h - .05, index - .18, f'n={h}', va='center', ha='right', fontsize=8)
    ax.set_yticks(y, labels); ax.axvline(0, color='black', linewidth=.8)
    ax.set_xlabel('Число эпизодов (влево — harmed, вправо — corrected)')
    ax.set_title(f'Equal review budget: paired changes vs B0 (n pairs={sum(int(r.get("n", 0) or 0) for r in selected)})')
    ax.legend(loc='lower right', fontsize=8); ax.grid(axis='x', alpha=.25)
    _save(fig, output / 'equal_budget.png')


def _layer_maps(output, root):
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
    plt = _plt()
    groups = defaultdict(list)
    for log in logs:
        groups[(log.environment.value, log.split, log.mode)].append(log)
    if not groups:
        _placeholder(output / 'resources.png', 'Resource usage',
                     'Нет сохранённых эпизодов для оценки времени.')
        return
    keys = sorted(groups)
    labels = [f'{env}/{split}/{mode}' for env, split, mode in keys]
    means = [float(np.mean([l.duration_ms for l in groups[key]])) if groups[key] else 0 for key in keys]
    ns = [len(groups[key]) for key in keys]
    fig, ax = plt.subplots(figsize=(max(9, len(labels) * .45), 4.8))
    ax.bar(range(len(labels)), means, color='#457b9d', label='Mean wall time per episode')
    for i, (value, n) in enumerate(zip(means, ns)):
        ax.text(i, value, f'n={n}', ha='center', va='bottom', fontsize=7, rotation=90)
    ax.set_xticks(range(len(labels)), labels, rotation=70, ha='right')
    ax.set_ylabel('Миллисекунды на эпизод')
    ax.set_title(f'Recorded episode duration (N episodes={sum(ns)}); tokens/VRAM/cost not logged')
    ax.legend(loc='best', fontsize=8); ax.grid(axis='y', alpha=.25)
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
    _placeholder(output / 'transfer_adaptive.png', 'Transfer / adaptive conditions',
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

