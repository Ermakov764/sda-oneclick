"""The scientific CPU profile must not be silently reduced during preparation."""
import os
import subprocess
import sys
from pathlib import Path

import yaml


def test_cpu_7b_profile_is_preserved(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    output = tmp_path / 'resolved.yaml'
    env = os.environ.copy()
    for key in ('MODEL', 'RECEIVER_MODEL', 'DEVICE', 'DTYPE', 'QUANTIZATION',
                'ALLOW_MISSING_BEHAVIOR', 'JUDGE_BACKEND'):
        env.pop(key, None)
    env['JUDGE_API_KEY'] = 'test-only'
    subprocess.run([sys.executable, str(repo.parent / 'scripts' / 'prepare.py'),
                    '--base', str(repo / 'configs' / 'cpu_7b.yaml'),
                    '--out', str(output), '--run-id', 'test'],
                   env=env, check=True, capture_output=True, text=True)
    cfg = yaml.safe_load(output.read_text())
    assert cfg['model']['actor'] == 'Qwen/Qwen2.5-7B-Instruct'
    assert cfg['model']['device'] == 'cpu'
    assert cfg['model']['quantization'] == '4bit'
    assert cfg['latent']['allow_missing_behavior'] is False
