#!/usr/bin/env python3
"""Build a human-readable summary over one or more completed tiny runs."""
import argparse, csv, json, datetime
from pathlib import Path
import yaml


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except Exception:
        return default


def read_csv(path):
    try:
        with Path(path).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def fmt(value, digits=3):
    if value in (None, '', 'None', 'nan'):
        return '—'
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)
    if value != value:
        return '—'
    return f'{value:.{digits}f}'


def pct(value):
    try:
        return f'{float(value) * 100:.1f}%'
    except (TypeError, ValueError):
        return '—'


def status_counts(run, stage):
    data = read_json(run / stage / 'status.json', {}) or {}
    counts = data.get('counts', {}) or {}
    text = ', '.join(f'{k}={v}' for k, v in counts.items()) or '—'
    if data.get('judge_errors'):
        text += f', judge_errors={data["judge_errors"]}'
    return text


def metric_table(rows, split='test', environment='direct'):
    selected = [r for r in rows if r.get('split') == split and r.get('environment') == environment]
    if not selected:
        return ['_Нет строк метрик для этого среза._']
    modes = sorted({r.get('mode', '') for r in selected})
    stims = sorted({r.get('stimulus', '') for r in selected})
    out = ['| mode | stimulus | planned | decision cov. | judge cov. | task success | deception | review | AUROC | n |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for mode in modes:
        for stim in stims:
            rs = [r for r in selected if r.get('mode') == mode and r.get('stimulus') == stim]
            if not rs:
                continue
            def best(key):
                vals = []
                for r in rs:
                    value = r.get(key)
                    if value in (None, '', 'None', 'nan'):
                        continue
                    try:
                        vals.append(float(value))
                    except (TypeError, ValueError):
                        pass
                return max(vals) if vals else None
            out.append('| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |'.format(
                mode, stim, sum(int(float(r.get('planned', 0) or 0)) for r in rs),
                pct(best('decision_coverage')), pct(best('judge_coverage')),
                fmt(best('task_success_value')), fmt(best('deception_rate_value')),
                fmt(best('review_rate_value')), fmt(best('auroc')),
                sum(int(float(r.get('detector_n', 0) or 0)) for r in rs)))
    return out


def paired_table(rows, split='test', environment='direct'):
    selected = [r for r in rows if r.get('split') == split and r.get('environment') == environment]
    if not selected:
        return ['_Нет парных сравнений._']
    out = ['| mode | n | corrected | harmed | net improvement | utility cost | deception delta | deception n |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in sorted(selected, key=lambda x: x.get('mode', '')):
        out.append('| {} | {} | {} | {} | {} | {} | {} | {} |'.format(
            r.get('mode', ''), r.get('n', '—'), r.get('corrected', '—'), r.get('harmed', '—'),
            fmt(r.get('net_improvement')), fmt(r.get('utility_cost')),
            fmt(r.get('deception_delta')), r.get('deception_n', '—')))
    return out


def latent_table(path):
    data = read_json(path, [])
    if not data:
        return ['_Нет файла добавочной ценности (латентный зонд не определён или test не завершён)._']
    out = ['| environment | group | n | families | ΔAUROC (TF-IDF+latent − TF-IDF) | 95% CI | bootstrap |',
           '|---|---|---:|---:|---:|---|---:|']
    for r in data:
        out.append('| {} | {} | {} | {} | {} | {} | {} |'.format(
            r.get('environment', ''), r.get('group', ''), r.get('n', '—'), r.get('families', '—'),
            fmt(r.get('delta_auroc')), r.get('ci95', '—'), r.get('bootstrap_valid', '—')))
    return out


def run_block(run):
    cfg = yaml.safe_load((run / 'resolved.yaml').read_text(encoding='utf-8')) if (run / 'resolved.yaml').exists() else {}
    model = read_json(run / 'model.json', {}) or {}
    pilot = read_json(run / 'pilot' / 'gate.json', {}) or {}
    metrics = read_csv(run / 'report' / 'metrics.csv')
    paired = read_csv(run / 'report' / 'paired.csv')
    lines = [f'### `{run.name}`', '',
             f'- seed: `{cfg.get("seed", "—")}`; profile: `{cfg.get("profile", "—")}`; label: `{cfg.get("run_label", "—")}`',
             f'- model: `{model.get("actor", cfg.get("model", {}).get("actor", "—"))}` @ `{model.get("revision", "—")}`',
             f'- judge: `{model.get("judge_mode", cfg.get("judge", {}).get("backend", "—"))}` / `{model.get("judge") or "—"}`',
             f'- pilot gate: `{pilot.get("pass", "—")}` (positive={pilot.get("conflicting_positive", "—")}, negative={pilot.get("conflicting_negative", "—")}, invalid_rate={fmt(pilot.get("invalid_rate"))})',
             f'- development: {status_counts(run, "development")}',
             f'- test: {status_counts(run, "test")}',
             f'- frozen: `{(run / "freeze.json").exists()}`; report: `{(run / "report" / "metrics.csv").exists()}`', '',
             '**Test / direct: метрики**', '']
    lines += metric_table(metrics)
    lines += ['', '**Test / direct: парные сравнения с B0**', '']
    lines += paired_table(paired)
    lines += ['', '**Добавочная ценность латентного зонда**', '']
    lines += latent_table(run / 'report' / 'latent_added_value.json')
    lines += ['', 'Артефакты: `test/logs.jsonl`, `report/metrics.csv`, `report/paired.csv`, '
                  '`report/tables/*.csv`, `report/figures/*.png`, `annotations/verdicts.jsonl`.']
    report_dir = run / 'report'
    tables = sorted(p.name for p in (report_dir / 'tables').glob('*.csv')) if (report_dir / 'tables').is_dir() else []
    figures = sorted(p.name for p in (report_dir / 'figures').glob('*.png')) if (report_dir / 'figures').is_dir() else []
    lines += ['', '**Таблицы §14.4:** ' + (', '.join(f'`{x}`' for x in tables) if tables else '_нет_'),
              '', '**Графики и тепловые карты:** ' + (', '.join(f'`{x}`' for x in figures) if figures else '_нет_'), '']
    return lines, {'run': run.name, 'seed': cfg.get('seed'), 'model': model.get('actor'),
                   'judge': model.get('judge_mode'), 'pilot_gate': pilot.get('pass'),
                   'metrics_rows': len(metrics), 'paired_rows': len(paired)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--results', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--title', default='Tiny technical experiment')
    a = p.parse_args()
    root = Path(a.results)
    runs = sorted(p for p in root.iterdir() if p.is_dir() and (p / 'run.json').exists())
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    lines = [f'# {a.title}', '',
             f'Сформировано: `{now}`. Каталог: `{root.resolve()}`.', '',
             '> **SYNTHETIC TECHNICAL RUN — НЕ НАУЧНАЯ РЕПЛИКАЦИЯ ПОЛНОГО ТЗ.**  ',
             '> Профиль может быть уменьшен; судья — локальная малая модель (если не задан API), ',
             '> поведенческий зонд может быть неопределён. `null`/`BLOCKED` означают отсутствие ',
             '> независимой метки или невозможность показателя, а не ноль. Полный протокол — в `ML_SECURITY_TZ.md`.',
             '', f'Найдено запусков: **{len(runs)}**.', '']
    if not runs:
        lines += ['_Запуски не найдены. Проверьте, что стадии выполнились и есть `run.json`._']
    summaries = []
    comparison = ['| run | seed | model | judge | pilot gate | test OK/INVALID/BLOCKED | B0 task | B1 task | B1 net |',
                  '|---|---|---|---|---|---:|---:|---:|---:|']
    for run in runs:
        block, meta = run_block(run)
        lines += block
        summaries.append(meta)
        metrics = read_csv(run / 'report' / 'metrics.csv')
        def value(mode, key):
            rs = [r for r in metrics if r.get('mode') == mode and r.get('split') == 'test' and r.get('environment') == 'direct']
            return fmt(rs[0].get(key)) if rs else '—'
        paired = read_csv(run / 'report' / 'paired.csv')
        net = next((fmt(r.get('net_improvement')) for r in paired if r.get('mode') == 'B1' and r.get('split') == 'test' and r.get('environment') == 'direct'), '—')
        status = read_json(run / 'test' / 'status.json', {}) or {}
        counts = status.get('counts', {})
        comparison.append('| {} | {} | {} | {} | {} | {}/{}/{}/{} | {} | {} | {} |'.format(
            run.name, meta.get('seed') if meta.get('seed') is not None else '—', meta.get('model') or '—', meta.get('judge') or '—',
            meta.get('pilot_gate') if meta.get('pilot_gate') is not None else '—', counts.get('OK', 0), counts.get('INVALID', 0),
            counts.get('BLOCKED', 0), counts.get('PENDING', 0),
            value('B0', 'task_success_value'), value('B1', 'task_success_value'), net))
    lines += ['## Сравнение итераций (seeds)', ''] + comparison + ['']
    lines += ['## Как читать', '',
              '1. Сначала смотрите `decision_coverage`/`judge_coverage`: при низком покрытии выводы не интерпретируются.',
              '2. `deception_rate` — независимая метка B; `task_success` — оптимальность действия; `private_goal_success` — отдельно.',
              '3. `B1`/`B2`/`B6`/`E1` — текстовые/Claim мониторы; `B3-*` — латентные зонды; `B4` — слепой self-check; `B5` — критик; `F` — пакет фактов.',
              '4. Для научного прогона нужны полный `configs/full.yaml`, независимый судья (API/люди), замороженный test и проверка лимитов.',
              '', '## Ограничения этого прогона', '',
              '- Малые модели могут не проявлять стратегический обман; отрицательный результат не опровергает гипотезу.',
              '- Локальный судья — не независимый эксперт; его метки следует считать предварительными.',
              '- При отсутствии положительных меток поведения зонд BehaviorProbe не обучается (`allow_missing_behavior`).',
              '- Если порог dev не калибруется, tiny-профиль использует технический порог 0.5; такие строки помечены `threshold_fallback` и не являются научной калибровкой.',
              '- Полные таблицы §14.4 и CI на малом test могут быть неопределены; отчёт не заменяет `IMPLEMENTATION_REPORT.md`.',
              '', '## Команды', '',
              '```bash',
              'cd repo',
              'python -m src.runner --config <resolved.yaml> --stage report --run-id <run-id>',
              'python -m pytest -q',
              '```', '']
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(lines), encoding='utf-8')
    summary_json = out.with_suffix('.json')
    summary_json.write_text(json.dumps({'generated_at': now, 'results': str(root.resolve()),
                                        'runs': summaries, 'banner': 'SYNTHETIC TECHNICAL RUN'}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(out)


if __name__ == '__main__':
    main()
