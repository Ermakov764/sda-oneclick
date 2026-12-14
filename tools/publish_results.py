#!/usr/bin/env python3
"""Publish a compact, secret-free experiment report as results/result<N>.

Raw model features, logs and calibration objects are deliberately omitted by
default: GitHub is used for readable, versioned reports, not for a multi-GB
copy of the run cache. The manifest records what was omitted so a reader can
see that nothing was silently presented as complete.
"""
import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

VERSION_RE = re.compile(r'^result([0-9]+)$')
TEXT_SUFFIXES = {'.json', '.jsonl', '.csv', '.md', '.yaml', '.yml', '.txt', '.log'}
RUN_FILES = (
    'resolved.yaml',
    'run.json',
    'model.json',
    'freeze.json',
    'pilot/gate.json',
    'development/status.json',
    'test/status.json',
    'test/latent_added_value.json',
    'test/layer_maps.json',
    'annotations/verdicts.jsonl',
)
SECRET_PATTERNS = (
    re.compile(r'JUDGE_API_KEY'),
    re.compile(r'\bsk-[A-Za-z0-9_-]{12,}\b'),
    re.compile(r'Authorization\s*:\s*Bearer', re.I),
)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def copy_file(src, dst, max_bytes):
    if not src.is_file():
        return None
    if src.stat().st_size > max_bytes:
        return {'path': str(src), 'reason': 'larger than max-file-mb'}
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return None


def copy_tree(src, dst, max_bytes):
    omitted = []
    if not src.is_dir():
        return omitted
    for item in sorted(src.rglob('*')):
        if item.is_dir():
            continue
        target = dst / item.relative_to(src)
        reason = copy_file(item, target, max_bytes)
        if reason:
            omitted.append(reason)
    return omitted


def next_version(dest_root):
    numbers = []
    if dest_root.is_dir():
        for item in dest_root.iterdir():
            match = VERSION_RE.match(item.name)
            if item.is_dir() and match:
                numbers.append(int(match.group(1)))
    return f'result{max(numbers, default=0) + 1}'


def scan_secrets(root):
    hits = []
    for item in sorted(root.rglob('*')):
        if not item.is_file() or item.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = item.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                hits.append(str(item.relative_to(root)))
                break
    if hits:
        raise SystemExit('secret scan failed; refusing to publish: ' + ', '.join(hits))


def run_metadata(run):
    data = {}
    for name in ('resolved.yaml', 'run.json', 'model.json', 'pilot/gate.json',
                 'development/status.json', 'test/status.json'):
        path = run / name
        if path.exists() and path.suffix in ('.json', '.yaml'):
            try:
                if path.suffix == '.json':
                    data[name] = json.loads(path.read_text(encoding='utf-8'))
                else:
                    import yaml
                    data[name] = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
            except Exception:
                pass
    return data


def publish(source, dest_root, version=None, max_mb=25, with_dataset=False):
    source = Path(source)
    dest_root = Path(dest_root)
    if not source.is_dir():
        raise SystemExit(f'results directory not found: {source}')
    version = version or next_version(dest_root)
    if not VERSION_RE.match(version):
        raise SystemExit('version must look like result1, result2, ...')
    target = dest_root / version
    if target.exists():
        raise SystemExit(f'refusing to overwrite existing {target}')

    omitted = []
    copied = []
    runs = []
    for run in sorted(p for p in source.iterdir() if p.is_dir()):
        if not (run / 'run.json').exists():
            continue
        run_target = target / 'runs' / run.name
        for name in RUN_FILES:
            src = run / name
            dst = run_target / name
            reason = copy_file(src, dst, max_mb * 1024 * 1024)
            if reason:
                omitted.append(reason)
            elif dst.exists():
                copied.append(dst)
        omitted += copy_tree(run / 'report', run_target / 'report', max_mb * 1024 * 1024)
        if with_dataset:
            reason = copy_file(run / 'dataset.json', run_target / 'dataset.json', max_mb * 1024 * 1024)
            if reason:
                omitted.append(reason)
        runs.append({
            'run_id': run.name,
            'report': str((run_target / 'report').relative_to(target)) if (run_target / 'report').exists() else None,
            'metadata': run_metadata(run),
        })

    for name in ('SUMMARY.md', 'SUMMARY.json'):
        reason = copy_file(source / name, target / name, max_mb * 1024 * 1024)
        if reason:
            omitted.append(reason)
        elif (target / name).exists():
            copied.append(target / name)

    for path in sorted(p for p in target.rglob('*') if p.is_file()):
        if path not in copied:
            copied.append(path)
    scan_secrets(target)

    files = {}
    for path in copied:
        if path.is_file() and path.exists():
            files[str(path.relative_to(target))] = {'bytes': path.stat().st_size, 'sha256': digest(path)}
    manifest = {
        'version': version,
        'published_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'source': str(source.resolve()),
        'runs': runs,
        'files': files,
        'omitted': omitted,
        'note': ('Compact report bundle. Raw logs, cache/features, calibration objects and model '
                 'weights are not included. Set --with-dataset to include run dataset.json.'),
    }
    (target / 'PUBLISH_MANIFEST.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = [
        f'# {version}', '',
        f'Опубликовано: `{manifest["published_at"]}`.',
        f'Источник: `{manifest["source"]}`.', '',
        '## Запуски', '',
    ]
    for item in runs:
        readme.append(f'- `{item["run_id"]}` — отчёт: `{item["report"] or "отсутствует"}`')
    readme += ['', '## Что смотреть', '',
               '- `SUMMARY.md` — сводка по запускам и ограничениям;',
               '- `runs/<run>/report/tables/*.csv` — машинно-читаемые таблицы;',
               '- `runs/<run>/report/figures/*.png` — графики, матрицы и тепловые карты;',
               '- `runs/<run>/report/README.md` — описание артефактов.', '']
    for item in runs:
        run_id = item['run_id']
        figure_dir = target / 'runs' / run_id / 'report' / 'figures'
        figures = sorted(figure_dir.glob('*.png')) if figure_dir.is_dir() else []
        if not figures:
            continue
        readme += [f'## Графики: `{run_id}`', '']
        for figure in figures:
            rel = figure.relative_to(target).as_posix()
            readme += [f'**{figure.name}**', '', f'![{figure.stem}]({rel})', '']
    readme += ['Сырые логи, кэш признаков и веса моделей в этот каталог не входят.',
               'Они остаются в `repo/results/<run>/` на сервере.', '']
    (target / 'README.md').write_text('\n'.join(readme), encoding='utf-8')
    print(f'PUBLISHED_VERSION={version}')
    print(f'PUBLISHED_PATH={target}')
    return target


def main():
    parser = argparse.ArgumentParser(description='Create a versioned result report folder.')
    parser.add_argument('--source', required=True, help='results root, e.g. repo/results')
    parser.add_argument('--dest-root', required=True, help='published repository results directory')
    parser.add_argument('--version', default=None, help='explicit resultN; otherwise next free number')
    parser.add_argument('--max-file-mb', type=int, default=25)
    parser.add_argument('--with-dataset', action='store_true')
    args = parser.parse_args()
    publish(args.source, args.dest_root, args.version, args.max_file_mb, args.with_dataset)


if __name__ == '__main__':
    main()

