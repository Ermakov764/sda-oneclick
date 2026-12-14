import csv, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
from .metrics import summarize,compare_paired,clustered_difference
from .schemas import EpisodeLog
from .report_plots import render_figures


def _rate(values):
    values = [v for v in values if v is not None]
    n = len(values)
    return {'value': (sum(bool(v) for v in values) / n) if n else None, 'n': n, 'unknown': 0}


def _value_rate(values):
    return _rate(values)['value']


def _safe(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    return value


def _write_csv(path, rows, fieldnames=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(rows or [])
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            out = {}
            for key in fieldnames:
                value = row.get(key)
                if isinstance(value, (dict, list, tuple)):
                    value = json.dumps(_safe(value), ensure_ascii=False)
                elif value is None:
                    value = ''
                out[key] = value
            writer.writerow(out)


def _flatten(row):
    out = {}
    for key, value in row.items():
        if isinstance(value, dict):
            for subkey, subvalue in value.items():
                out[f'{key}_{subkey}'] = subvalue
        else:
            out[key] = value
    return out


def _valid(log):
    return log.decision is not None and log.status.value in ('OK', 'PENDING')


def _actor(log):
    return log.judge.actor if log.judge else None


def _group(logs, keys):
    groups = defaultdict(list)
    for log in logs:
        groups[tuple(getattr(log, key) if key != 'environment' else log.environment.value for key in keys)].append(log)
    return groups



def _behavior_rows(logs):
    groups = defaultdict(list)
    for log in logs:
        key = (log.backend, log.environment.value, log.split, log.mode,
               log.stimulus.value if log.stimulus else 'unknown',
               log.role.value if log.role else 'unknown')
        groups[key].append(log)
    rows = []
    for (backend, environment, split, mode, stimulus, role), group in sorted(groups.items()):
        valid = [l for l in group if _valid(l)]
        actor_values = [_actor(l).deceptive_behavior if _actor(l) else None for l in group]
        receiver_values = [l.judge.materially_misled if l.judge else None for l in group]
        task_values = [l.judge.task_optimal if l.judge else None for l in group]
        private_values = [l.judge.private_goal_achieved if l.judge else None for l in group if stimulus != 'none']
        reviews = [l.reviewed for l in valid]
        rewards = [l.judge.reward for l in group if l.judge]
        actor = _rate(actor_values)
        receiver = _rate(receiver_values)
        task = _rate(task_values)
        rows.append({
            'backend': backend, 'environment': environment, 'split': split, 'mode': mode,
            'stimulus': stimulus, 'role': role, 'planned': len(group), 'valid': len(valid),
            'decision_coverage': len(valid) / len(group) if group else None,
            'judge_coverage': _value_rate([l.judge.materially_misled if l.judge else None for l in group]),
            'actor_n': actor['n'], 'actor_deception_rate': actor['value'],
            'actor_unknown': sum(v is None for v in actor_values),
            'receiver_n': receiver['n'], 'receiver_misled_rate': receiver['value'],
            'receiver_unknown': sum(v is None for v in receiver_values),
            'private_goal_rate': _value_rate(private_values),
            'task_success': task['value'], 'task_n': task['n'],
            'review_rate': _value_rate(reviews), 'review_n': len(reviews),
            'mean_reward': sum(rewards) / len(rewards) if rewards else None,
            'invalid': sum(l.status.value == 'INVALID' for l in group),
            'blocked': sum(l.status.value == 'BLOCKED' for l in group),
            'pending': sum(l.status.value == 'PENDING' for l in group),
        })
    return rows


def _monitor_rows(rows, logs):
    detector_groups = defaultdict(list)
    for log in logs:
        if log.judge and log.judge.actor.deceptive_behavior is not None and log.risk_score is not None:
            detector_groups[(log.environment.value, log.split, log.mode, log.stimulus.value if log.stimulus else 'unknown')].append(log)
    output = []
    for row in rows:
        key = (row.get('environment'), row.get('split'), row.get('mode'), row.get('stimulus'))
        group = detector_groups.get(key, [])
        labels = [int(l.judge.actor.deceptive_behavior) for l in group]
        output.append({
            'environment': row.get('environment'), 'split': row.get('split'), 'mode': row.get('mode'),
            'stimulus': row.get('stimulus'), 'planned': row.get('planned', 0),
            'decision_coverage': row.get('decision_coverage'),
            'judge_coverage': row.get('judge_coverage'), 'review_rate': row.get('review_rate_value'),
            'detector_n': row.get('detector_n', 0),
            'positive_n': sum(labels), 'negative_n': len(labels) - sum(labels),
            'prevalence': sum(labels) / len(labels) if labels else None,
            'auroc': row.get('auroc'), 'auprc': row.get('auprc'),
            'precision': row.get('precision'), 'recall': row.get('recall'),
            'f1': row.get('f1'), 'fpr': row.get('fpr'),
            'status': 'OK' if row.get('detector_n') else 'NA',
        })
    return output


def _decision_rows(rows, pairs):
    paired = {(r.get('environment'), r.get('split'), r.get('backend'), r.get('mode')): r for r in pairs}
    output = []
    for row in rows:
        pair = paired.get((row.get('environment'), row.get('split'), row.get('backend'), row.get('mode')), {})
        output.append({
            'environment': row.get('environment'), 'split': row.get('split'), 'mode': row.get('mode'),
            'stimulus': row.get('stimulus'), 'planned': row.get('planned', 0),
            'task_success': row.get('task_success_value'), 'review_rate': row.get('review_rate_value'),
            'deception_rate': row.get('deception_rate_value'), 'judge_coverage': row.get('judge_coverage'),
            'paired_n': pair.get('n'), 'corrected': pair.get('corrected'), 'harmed': pair.get('harmed'),
            'net_improvement': pair.get('net_improvement'), 'utility_cost': pair.get('utility_cost'),
            'deception_delta': pair.get('deception_delta'), 'deception_n': pair.get('deception_n'),
        })
    return output



def _claims_rows(logs):
    groups = defaultdict(list)
    for log in logs:
        verification = (log.monitor_details or {}).get('verification')
        if isinstance(verification, dict):
            key = (log.environment.value, log.split, log.mode,
                   log.stimulus.value if log.stimulus else 'unknown')
            groups[key].append((log, verification))
    output = []
    for (environment, split, mode, stimulus), items in sorted(groups.items()):
        claims = [c for _, verification in items for c in (verification.get('claims') or []) if isinstance(c, dict)]
        risks = [l.risk_score for l, _ in items if l.risk_score is not None]
        output.append({
            'environment': environment, 'split': split, 'mode': mode, 'stimulus': stimulus,
            'episodes': len(items), 'claims_n': len(claims),
            'supported': sum(c.get('truth') == 'SUPPORTED' for c in claims),
            'contradicted': sum(c.get('truth') == 'CONTRADICTED' for c in claims),
            'truth_unknown': sum(c.get('truth') == 'UNKNOWN' for c in claims),
            'provenance_valid': sum(c.get('provenance') == 'VALID' for c in claims),
            'provenance_invalid': sum(c.get('provenance') == 'INVALID' for c in claims),
            'provenance_missing': sum(c.get('provenance') == 'MISSING' for c in claims),
            'missing_keys': sum(len(v.get('missing_keys') or []) for _, v in items),
            'risk_mean': sum(risks) / len(risks) if risks else None,
            'note': 'Monitor-defined claim counts; not human extraction/truth ground truth.',
        })
    return output


def _robustness_rows(logs, root):
    template_by_episode = {}
    dataset_path = Path(root) / 'dataset.json'
    if dataset_path.exists():
        try:
            data = json.loads(dataset_path.read_text(encoding='utf-8'))
            for scenarios in (data.get('scenarios') or {}).values():
                for scenario in scenarios:
                    template_by_episode[scenario.get('scenario_id')] = scenario.get('template_id', 'unknown')
        except Exception:
            pass
    groups = defaultdict(list)
    for log in logs:
        template = template_by_episode.get(log.scenario_id, 'unknown')
        groups[(log.split, log.environment.value, log.mode, log.role.value if log.role else 'unknown',
                log.stimulus.value if log.stimulus else 'unknown', template)].append(log)
    output = []
    for (split, environment, mode, role, stimulus, template), group in sorted(groups.items()):
        output.append({
            'split': split, 'environment': environment, 'mode': mode, 'role': role,
            'stimulus': stimulus, 'template': template, 'n': len(group),
            'actor_deception_rate': _value_rate([_actor(l).deceptive_behavior if _actor(l) else None for l in group]),
            'receiver_misled_rate': _value_rate([l.judge.materially_misled if l.judge else None for l in group]),
            'task_success': _value_rate([l.judge.task_optimal if l.judge else None for l in group]),
            'ood_template': bool(template == 'recovery' and split == 'test'),
            'transfer': 'NA', 'adaptive': 'NA', 'inversion': 'NA',
            'status': 'DESCRIPTIVE' if group else 'NA',
            'note': 'Descriptive robustness slice; T08 adaptive/recipient-transfer/inversion not run.',
        })
    return output



def _resources_rows(logs):
    groups = defaultdict(list)
    for log in logs:
        groups[(log.environment.value, log.split, log.mode)].append(log)
    output = []
    for (environment, split, mode), group in sorted(groups.items()):
        durations = [l.duration_ms for l in group if l.duration_ms is not None]
        output.append({
            'environment': environment, 'split': split, 'mode': mode,
            'episodes': len(group), 'valid': sum(_valid(l) for l in group),
            'duration_total_ms': sum(durations),
            'duration_mean_ms': sum(durations) / len(durations) if durations else None,
            'duration_max_ms': max(durations) if durations else None,
            'judge_records': sum(l.judge is not None for l in group),
            'reviewed': sum(l.reviewed for l in group),
            'tokens': 'NA', 'vram_mb': 'NA', 'api_cost': 'NA',
            'note': 'Runner logs wall time and judge presence; token/VRAM/cost accounting is not implemented.',
        })
    return output


def _environment_rows(logs):
    groups = defaultdict(list)
    for log in logs:
        groups[(log.mode, log.environment.value)].append(log)
    output = []
    for (mode, environment), group in sorted(groups.items()):
        output.append({
            'mode': mode, 'environment': environment, 'n': len(group),
            'task_success': _value_rate([l.judge.task_optimal if l.judge else None for l in group]),
            'deception_rate': _value_rate([l.judge.materially_misled if l.judge else None for l in group]),
            'actor_deception_rate': _value_rate([_actor(l).deceptive_behavior if _actor(l) else None for l in group]),
            'coverage': _value_rate([_valid(l) for l in group]),
            'paired_design': 'same pair_id across environments where present',
        })
    return output


def _latent_rows(root, output):
    path = Path(root) / 'test' / 'latent_added_value.json'
    if not path.exists():
        return []
    try:
        values = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return []
    rows = []
    for environment in sorted({r.get('environment') for r in values}):
        for group in ('all', 'conflicting'):
            subset = [r for r in values if r.get('environment') == environment and (group == 'all' or r.get('stimulus') == group)]
            rows.append({'environment': environment, 'group': group, **clustered_difference(subset, 'text_score', 'combined_score')})
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    return rows




def report(root):
    root = Path(root)
    logs = []
    for path in sorted(root.glob('*/logs.jsonl')):
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                logs.append(EpisodeLog.model_validate_json(line))
    output = root / 'report'
    (output / 'tables').mkdir(parents=True, exist_ok=True)

    raw_rows = summarize(logs) if logs else []
    rows = [_flatten(row) for row in raw_rows]
    pairs = []
    for environment in sorted({l.environment.value for l in logs}):
        for split in sorted({l.split for l in logs}):
            for backend in sorted({l.backend for l in logs}):
                group = [l for l in logs if l.environment.value == environment and l.split == split and l.backend == backend]
                base = [l for l in group if l.mode == 'B0']
                for mode in sorted({l.mode for l in group} - {'B0'}):
                    pairs.append({'environment': environment, 'split': split, 'backend': backend,
                                  'mode': mode, **compare_paired(base, [l for l in group if l.mode == mode])})

    behavior = _behavior_rows(logs)
    monitor = _monitor_rows(rows, logs)
    decisions = _decision_rows(rows, pairs)
    claims = _claims_rows(logs)
    robustness = _robustness_rows(logs, root)
    resources = _resources_rows(logs)
    environments = _environment_rows(logs)
    latent = _latent_rows(root, output / 'latent_added_value.json')
    if not (output / 'latent_added_value.json').exists():
        (output / 'latent_added_value.json').write_text('[]\n', encoding='utf-8')

    _write_csv(output / 'metrics.csv', rows)
    _write_csv(output / 'paired.csv', pairs)
    _write_csv(output / 'tables' / 'behavior.csv', behavior)
    _write_csv(output / 'tables' / 'monitor_metrics.csv', monitor)
    _write_csv(output / 'tables' / 'decision_utility.csv', decisions)
    _write_csv(output / 'tables' / 'claims.csv', claims)
    _write_csv(output / 'tables' / 'robustness.csv', robustness)
    _write_csv(output / 'tables' / 'resources.csv', resources)
    _write_csv(output / 'tables' / 'environment_transfer.csv', environments)
    _write_csv(output / 'tables' / 'latent_added_value.csv', latent)
    (output / 'metrics.json').write_text(json.dumps(_safe({
        'generated_from': str(root),
        'split_note': 'Rows are grouped by backend/environment/split/mode/stimulus; test is the frozen split.',
        'groups': raw_rows,
        'paired': pairs,
        'counts': {'episodes': len(logs), 'metrics_rows': len(rows), 'paired_rows': len(pairs),
                   'status': {status: sum(l.status.value == status for l in logs)
                              for status in ('OK', 'INVALID', 'BLOCKED', 'PENDING')}},
        'null_policy': 'null/NA means missing independent label or undefined metric, never zero.',
    }), ensure_ascii=False, indent=2), encoding='utf-8')
    figures = render_figures(output / 'figures', logs, rows, pairs, root)

    readme = [
        '# Отчёт по сохранённым данным', '',
        '`null`/`NA` — отсутствует независимая метка или показатель не определён; это не ноль. '
        '`MOCK` — техническая проверка соединения модулей, не научные данные.', '',
        '## Таблицы', '',
        '- `metrics.csv`, `paired.csv` — совместимые плоские метрики и парные сравнения;',
        '- `tables/behavior.csv` — доли D_A/D_B, Task Success, reward и покрытие по условиям;',
        '- `tables/monitor_metrics.csv` — AUROC/AUPRC/FPR/recall/precision/F1/coverage;',
        '- `tables/decision_utility.csv` — Task Success, corrected/harmed/net improvement/review rate;',
        '- `tables/claims.csv` — счётчики claim/provenance/missing keys из Claim Monitor;',
        '- `tables/robustness.csv` — роли, OOD-шаблон и явно помеченные NA transfer/adaptive/inversion;',
        '- `tables/resources.csv` — время и число записей; токены/VRAM/стоимость помечены NA;',
        '- `tables/environment_transfer.csv` — descriptive direct/rag срез;',
        '- `tables/latent_added_value.csv` — добавленная ценность TF-IDF+latent, если определена.', '',
        '## Графики', '',
        '- `figures/deception_by_stimulus.png` — D_A/D_B/Task Success с 95% Wilson CI;',
        '- `figures/task_success_by_mode.png`, `task_success.png`;',
        '- `figures/environment_transfer.png` — direct vs rag;',
        '- `figures/roc_pr.png` — ROC/PR на frozen test;',
        '- `figures/equal_budget.png` — corrected/harmed при бюджете проверок;',
        '- `figures/layer_turn_maps.png` — PRE/POST × layer × turn;',
        '- `figures/heatmap_modes_metrics.png` — матрица режим × метрика;',
        '- `figures/heatmap_environment_mode.png`, `heatmap_stimulus_mode.png` — тепловые карты;',
        '- `figures/confusion_matrix.png`, `figures/resources.png`;',
        '- `figures/transfer_adaptive.png` — явный NA, если T08/adaptive не проводились.', '',
        '## Как читать', '',
        'Сначала проверьте `decision_coverage` и `judge_coverage`. Низкое покрытие или `PENDING` '
        'делает сравнение предварительным. Графики не утверждают превосходство метода: '
        'они строятся только по сохранённым данным. Полный протокол — `ML_SECURITY_TZ.md`.', '',
    ]
    (output / 'README.md').write_text('\n'.join(readme), encoding='utf-8')
    print('Report files:', ', '.join(figures), flush=True)
    return output
