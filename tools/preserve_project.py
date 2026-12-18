#!/usr/bin/env python3
"""Preserve local project variants with content deduplication and a checked inventory.

Does not run models, extract archives onto the filesystem, or change source files.
Run from the study worktree: python3 tools/preserve_project.py [--verify]
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'preservation' / '20261218'
BASE = ROOT.parent.parent
DOWNLOADS = Path.home() / 'Загрузки'
PRUNE = {'.weight-release-20261218', '.git', '.hf-cache', '__pycache__', '.pytest_cache', '.mypy_cache', 'node_modules', 'preservation'}
SECRET = re.compile(rb'(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)')
excluded = []

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def restricted(parts):
    return any(p in PRUNE or p.startswith('.venv') or p in {'.sda_env', '.env'} or (p.startswith('.env.') and p != '.env.example') or p.endswith(('.pem', '.key', '.safetensors', '.gguf')) for p in parts)

def scan(data, name, depth=0):
    if SECRET.search(data):
        raise ValueError(f'Credential-like content: {name} (value withheld)')
    if depth > 8:
        raise ValueError(f'Archive nesting limit: {name}')
    stream = io.BytesIO(data)
    if zipfile.is_zipfile(stream):
        with zipfile.ZipFile(stream) as z:
            for i in z.infolist():
                if i.is_dir():
                    continue
                if restricted(Path(i.filename).parts):
                    raise ValueError(f'Excluded member in archive: {name}:{i.filename}')
                if i.file_size > 250 * 1024**2:
                    raise ValueError(f'Oversized archive member: {name}:{i.filename}')
                scan(z.read(i), name + ':' + i.filename, depth + 1)
    elif name.endswith(('.tar.gz', '.tgz', '.tar')):
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as t:
            for i in t:
                if not i.isfile():
                    continue
                if restricted(Path(i.name).parts):
                    raise ValueError(f'Excluded member in archive: {name}:{i.name}')
                if i.size > 250 * 1024**2:
                    raise ValueError(f'Oversized archive member: {name}:{i.name}')
                scan(t.extractfile(i).read(), name + ':' + i.name, depth + 1)

def walk(source, group, skip=()):
    for here, dirs, names in os.walk(source):
        here = Path(here)
        dirs[:] = sorted(d for d in dirs if not restricted((d,)) and (here / d).resolve() not in skip and not (here / d).is_symlink())
        for name in sorted(names):
            p = here / name
            rel = p.relative_to(source)
            if restricted(rel.parts) or p.is_symlink():
                excluded.append({'group': group, 'path': str(rel), 'reason': 'credential, environment, weights, cache or symlink policy'})
                continue
            yield group, str(rel), p

def sources():
    # Include the entire current study tree, including ignored intermediate results.
    yield from walk(ROOT, 'study-workspace')
    yield from walk(ROOT.parent, 'original-main-workspace', skip=(ROOT.resolve(),))
    # Project root archives, initial assignment, lecture reference PDFs and root results.
    for p in sorted(BASE.iterdir()):
        if p.is_file():
            yield 'project-root', p.name, p
        elif p.name in {'results', 'лекции'}:
            yield from walk(p, 'project-root/' + p.name)
    for pattern in ('ML_SECURITY_TZ*.md', 'Qwen*.zip', 'Qwen_cases.html', 'Defense_RU*.md', 'check_prices*.py', 'sda-lab.html'):
        for p in sorted(DOWNLOADS.glob(pattern)):
            yield 'supplied-attachments', p.name, p
    for name in ('Вставленный текст.txt', '222222222222222.txt'):
        p = BASE.parent / name
        if p.is_file():
            yield 'supplied-attachments', name, p

def verify():
    rows = [json.loads(s) for s in (DEST / 'INVENTORY.jsonl').read_text().splitlines()]
    seen = {}
    for row in rows:
        p = ROOT / row['stored_at']
        if p not in seen:
            seen[p] = sha(p)
        if seen[p] != row['sha256']:
            raise ValueError('Inventory checksum mismatch: ' + row['stored_at'])
    print(json.dumps({'source_files': len(rows), 'stored_unique_files': len(seen), 'verified': True}))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    if parser.parse_args().verify:
        verify()
        return
    DEST.mkdir(parents=True, exist_ok=True)
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    index = {}
    for rel in tracked:
        p = ROOT / rel
        if rel and p.is_file() and not p.is_symlink() and not rel.startswith('preservation/'):
            index.setdefault(sha(p), rel)
    # Materialize source list before creating snapshots, preventing recursion.
    candidates = list(sources())
    rows, added, scanned = [], [], set()
    for group, rel, p in candidates:
        digest = sha(p)
        if digest not in index:
            if p.stat().st_size >= 100 * 1024**2:
                raise ValueError('GitHub file size limit: ' + str(p))
            if digest not in scanned:
                scan(p.read_bytes(), str(p))
                scanned.add(digest)
            target = DEST / group / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            index[digest] = str(target.relative_to(ROOT))
            added.append(index[digest])
        rows.append({'source_group': group, 'source_path': rel, 'bytes': p.stat().st_size, 'sha256': digest, 'stored_at': index[digest]})
    (DEST / 'INVENTORY.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    policy = {'excluded_directory_names': sorted(PRUNE), 'excluded_patterns': ['.venv*', '.env (except .env.example)', '.sda_env', '*.pem', '*.key', '*.safetensors', '*.gguf', 'symlinks'], 'excluded_files_seen': excluded, 'note': 'Pruned directories are excluded as whole trees; no credentials or downloaded LLM weights are required to reproduce archived analysis.'}
    (DEST / 'EXCLUSIONS.json').write_text(json.dumps(policy, ensure_ascii=False, indent=2) + '\n')
    sums = ''.join(f'{sha(ROOT / rel)}  {rel}\n' for rel in sorted(set(r['stored_at'] for r in rows)))
    (DEST / 'SHA256SUMS').write_text(sums)
    (DEST / 'summary.json').write_text(json.dumps({'source_files':len(rows), 'unique_files':len(set(r['stored_at'] for r in rows)), 'new_unique_files':len(added), 'new_bytes':sum((ROOT / x).stat().st_size for x in added), 'groups':{g:sum(r['source_group']==g for r in rows) for g in sorted(set(r['source_group'] for r in rows))}}, indent=2) + '\n')
    verify()
    print((DEST / 'summary.json').read_text())

if __name__ == '__main__':
    main()
