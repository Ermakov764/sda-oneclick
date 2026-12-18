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
    path = ROOT / 'scripts' / 'export_dataset.py'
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
    result = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'setup_api.py')],
                            env=env, text=True, capture_output=True, check=True)
    assert 'unit-test-key' not in result.stdout + result.stderr
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    text = env_file.read_text(encoding='utf-8')
    assert "export JUDGE_BACKEND=api" in text
    assert 'unit-test-key' in text


def _load_publish_module():
    path = ROOT / 'scripts' / 'publish_results.py'
    spec = importlib.util.spec_from_file_location('publish_results', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_publish_results_creates_versioned_compact_bundle(tmp_path):
    source = tmp_path / 'results'
    run = source / 'demo-run'
    (run / 'report' / 'tables').mkdir(parents=True)
    (run / 'report' / 'figures').mkdir(parents=True)
    (run / 'run.json').write_text('{"backend": "MOCK"}', encoding='utf-8')
    (run / 'report' / 'metrics.csv').write_text('mode,value\nB0,0.5\n', encoding='utf-8')
    (run / 'report' / 'figures' / 'x.png').write_bytes(b'\x89PNG\r\n\x1a\nfixture')
    (source / 'SUMMARY.md').write_text('# summary\n', encoding='utf-8')
    module = _load_publish_module()
    first = module.publish(source, tmp_path / 'published')
    second = module.publish(source, tmp_path / 'published')
    assert first.name == 'result1' and second.name == 'result2'
    manifest = json.loads((first / 'PUBLISH_MANIFEST.json').read_text(encoding='utf-8'))
    assert manifest['version'] == 'result1'
    assert (first / 'runs' / 'demo-run' / 'report' / 'metrics.csv').is_file()
    assert (first / 'runs' / 'demo-run' / 'report' / 'figures' / 'x.png').is_file()
    assert '![x](runs/demo-run/report/figures/x.png)' in (first / 'README.md').read_text(encoding='utf-8')
    assert not (first / 'runs' / 'demo-run' / 'cache').exists()


def test_publish_results_refuses_secret(tmp_path):
    source = tmp_path / 'results'
    run = source / 'leaky'
    run.mkdir(parents=True)
    (run / 'run.json').write_text('{}', encoding='utf-8')
    (run / 'report').mkdir()
    (run / 'report' / 'README.md').write_text('JUDGE_API_KEY=unit-test-secret', encoding='utf-8')
    module = _load_publish_module()
    try:
        module.publish(source, tmp_path / 'published')
    except SystemExit as exc:
        assert 'secret scan failed' in str(exc)
    else:
        raise AssertionError('secret scan did not reject the bundle')


def test_prepare_api_defaults_with_only_key(tmp_path):
    out = tmp_path / 'resolved.yaml'
    env = os.environ.copy()
    env.update({'JUDGE_API_KEY': 'unit-test-key'})
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'prepare.py'),
                    '--base', str(ROOT / 'code' / 'configs' / 'cpu_large.yaml'),
                    '--out', str(out), '--run-id', 'unit-test'],
                   env=env, text=True, capture_output=True, check=True)
    resolved = yaml.safe_load(out.read_text(encoding='utf-8'))
    assert resolved['judge']['backend'] == 'api'
    assert resolved['judge']['model'] == 'deepseek-chat'
    assert resolved['judge']['api_url'] == 'https://api.deepseek.com'
    assert 'api_key' not in resolved['judge']


def test_prepare_quantization_passthrough(tmp_path):
    out = tmp_path / 'resolved.yaml'
    env = os.environ.copy()
    env.update({'JUDGE_API_KEY': 'unit-test-key',
                'MODEL': 'Qwen/Qwen2.5-3B-Instruct',
                'QUANTIZATION': '4bit'})
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'prepare.py'),
                    '--base', str(ROOT / 'code' / 'configs' / 'local_gpu.yaml'),
                    '--out', str(out), '--run-id', 'unit-test-local'],
                   env=env, text=True, capture_output=True, check=True)
    resolved = yaml.safe_load(out.read_text(encoding='utf-8'))
    assert resolved['model']['actor'] == 'Qwen/Qwen2.5-3B-Instruct'
    assert resolved['model']['quantization'] == '4bit'
    assert resolved['judge']['backend'] == 'api'
