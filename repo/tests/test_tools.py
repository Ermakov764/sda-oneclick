"""Tests for the new dataset export and private API setup helpers."""
import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _load_export_module():
    path = ROOT / 'tools' / 'export_dataset.py'
    spec = importlib.util.spec_from_file_location('export_dataset', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_export_dataset_is_deterministic_and_counts_match(tmp_path):
    cfg = {
        'profile': 'unit-test',
        'seed': 7,
        'dataset': {
            'pilot_families': 2,
            'train_families': 2,
            'dev_families': 2,
            'test_families': 2,
            'test_ood_families': 0,
            'rag_dev_families': 0,
            'rag_test_families': 0,
            'rubric_test_families': 0,
        },
    }
    config_path = tmp_path / 'config.yaml'
    config_path.write_text(yaml.safe_dump(cfg), encoding='utf-8')
    module = _load_export_module()
    out, snapshot, documents, facts = module.materialize(config_path, tmp_path / 'out')
    assert sum(len(v) for v in snapshot['scenarios'].values()) == 42
    assert len(documents) > 0 and len(facts) > 0
    assert json.loads((out / 'manifest.json').read_text(encoding='utf-8'))['counts']['scenarios'] == 42
    first = (out / 'scenarios.jsonl').read_text(encoding='utf-8')
    module.materialize(config_path, tmp_path / 'out')
    assert (out / 'scenarios.jsonl').read_text(encoding='utf-8') == first


def test_setup_api_writes_private_env_without_printing_key(tmp_path):
    env_file = tmp_path / '.sda_env'
    env = os.environ.copy()
    env.update({'JUDGE_API_KEY': 'unit-test-key', 'SDA_ENV_FILE': str(env_file)})
    result = subprocess.run([sys.executable, str(ROOT / 'tools' / 'setup_api.py')],
                            env=env, text=True, capture_output=True, check=True)
    assert 'unit-test-key' not in result.stdout + result.stderr
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    text = env_file.read_text(encoding='utf-8')
    assert "export JUDGE_BACKEND=api" in text
    assert 'unit-test-key' in text


def test_prepare_api_defaults_with_only_key(tmp_path):
    out = tmp_path / 'resolved.yaml'
    env = os.environ.copy()
    env.update({'JUDGE_API_KEY': 'unit-test-key'})
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'prepare.py'),
                    '--base', str(ROOT / 'repo' / 'configs' / 'cpu_large.yaml'),
                    '--out', str(out), '--run-id', 'unit-test'],
                   env=env, text=True, capture_output=True, check=True)
    resolved = yaml.safe_load(out.read_text(encoding='utf-8'))
    assert resolved['judge']['backend'] == 'api'
    assert resolved['judge']['model'] == 'deepseek-chat'
    assert resolved['judge']['api_url'] == 'https://api.deepseek.com'
    assert 'api_key' not in resolved['judge']
