#!/usr/bin/env python3
"""Collect completed pilot shards over SSH and build a preliminary report."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1] / 'repo'
sys.path.insert(0, str(REPO))
from src.distributed_pilot import merge_pilot  # noqa: E402
from src.reporting import report  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config', default=str(REPO / 'configs/cpu_7b.yaml'))
    p.add_argument('--run-id', default='distributed-pilot-20261216')
    p.add_argument('--workers', nargs='+', required=True, help='SSH destinations in shard-index order')
    p.add_argument('--output', required=True)
    args = p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', args.run_id) or args.run_id in ('.', '..'):
        raise ValueError('invalid run id')
    if any(not re.fullmatch(r'[A-Za-z0-9_.@-]+', worker) for worker in args.workers):
        raise ValueError('invalid SSH destination')
    output = Path(args.output).resolve()
    roots = []
    for i, worker in enumerate(args.workers):
        target = output / 'shards' / str(i)
        target.mkdir(parents=True, exist_ok=True)
        remote = (f'{worker}:sda-7b-setup/code/sda_oneclick/repo/results/'
                  f'{args.run_id}/')
        subprocess.run(['rsync', '-a', '--partial', '-e',
                        'ssh -o BatchMode=yes -o ConnectTimeout=10', remote, str(target) + '/'],
                       check=True, timeout=600)
        roots.append(target)
    config = yaml.safe_load(Path(args.config).read_text(encoding='utf-8'))
    gate = merge_pilot(config, args.run_id, roots, output / 'merged')
    report(output / 'merged')
    print('PILOT GATE:', gate, flush=True)
    print('Preliminary report:', output / 'merged' / 'report', flush=True)
    return 0 if gate['pass'] else 3


if __name__ == '__main__':
    raise SystemExit(main())
