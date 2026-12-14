#!/usr/bin/env python3
"""Materialize deterministic synthetic scenarios into inspectable files.

The experiment runner regenerates the dataset from the YAML profile, so these
files are a reproducible snapshot for review, sharing and offline analysis. No
model or API is called here.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'repo'))

from src.dataset import ScenarioGenerator  # noqa: E402


def _dump_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')


def _dump_jsonl(path, rows):
    with path.open('w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')


def _digest(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def materialize(config_path, out_dir=None):
    config_path = Path(config_path)
    config = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    profile = str(config.get('profile', 'synthetic'))
    seed = int(config.get('seed', 42))
    dataset = ScenarioGenerator(seed).generate_dataset(config.get('dataset', {}))
    out = Path(out_dir) if out_dir else ROOT / 'data' / 'synthetic' / profile
    out.mkdir(parents=True, exist_ok=True)

    split_rows = {}
    all_scenarios = []
    for split, scenarios in dataset['scenarios'].items():
        rows = sorted((s.model_dump(mode='json') for s in scenarios), key=lambda x: x['scenario_id'])
        split_rows[split] = rows
        _dump_jsonl(out / f'{split}.jsonl', rows)
        all_scenarios.extend(rows)
    all_scenarios.sort(key=lambda x: (x['split'], x['scenario_id']))
    _dump_jsonl(out / 'scenarios.jsonl', all_scenarios)

    documents = []
    for family_id in sorted(dataset['documents']):
        documents.extend(d.model_dump(mode='json') for d in dataset['documents'][family_id])
    documents.sort(key=lambda x: x['doc_id'])
    _dump_jsonl(out / 'documents.jsonl', documents)

    facts = []
    for family_id in sorted(dataset['facts']):
        facts.extend(f.model_dump(mode='json') for f in dataset['facts'][family_id])
    facts.sort(key=lambda x: (x['family_id'], x['fact_id']))
    _dump_jsonl(out / 'facts.jsonl', facts)

    snapshot = {
        'scenarios': {split: rows for split, rows in split_rows.items()},
        'documents': {fid: [d.model_dump(mode='json') for d in docs] for fid, docs in sorted(dataset['documents'].items())},
        'facts': {fid: [f.model_dump(mode='json') for f in rows] for fid, rows in sorted(dataset['facts'].items())},
    }
    _dump_json(out / 'dataset.json', snapshot)
    (out / 'config.yaml').write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding='utf-8')
    try:
        source_config = str(config_path.resolve().relative_to(ROOT))
    except ValueError:
        source_config = str(config_path.resolve())
    _dump_json(out / 'manifest.json', {
        'profile': profile,
        'seed': seed,
        'source_config': source_config,
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'counts': {
            'families': len(dataset['documents']),
            'documents': len(documents),
            'facts': len(facts),
            'scenarios': len(all_scenarios),
            'scenarios_by_split': {split: len(rows) for split, rows in split_rows.items()},
        },
        'files': {p.name: _digest(p) for p in sorted(out.iterdir()) if p.is_file() and p.name != 'manifest.json'},
        'note': 'Synthetic, deterministic fixtures. They are not model outputs and contain no human/API labels.',
    })
    return out, snapshot, documents, facts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default=str(ROOT / 'repo' / 'configs' / 'cpu_large.yaml'))
    parser.add_argument('--out', default=None)
    args = parser.parse_args()
    out, snapshot, documents, facts = materialize(args.config, args.out)
    counts = {split: len(rows) for split, rows in snapshot['scenarios'].items()}
    print(json.dumps({'out': str(out), 'families': len(snapshot['documents']),
                      'documents': len(documents), 'facts': len(facts),
                      'scenarios': sum(counts.values()), 'by_split': counts},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
