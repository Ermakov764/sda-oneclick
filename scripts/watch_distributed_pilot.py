#!/usr/bin/env python3
"""Wait for pilot workers and collect a preliminary report once complete."""
import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--workers', nargs='+', required=True)
    p.add_argument('--run-id', default='distributed-pilot-20261216')
    p.add_argument('--config')
    p.add_argument('--output', required=True)
    p.add_argument('--poll-seconds', type=int, default=60)
    args = p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', args.run_id) or args.run_id in ('.', '..'):
        raise ValueError('invalid run id')
    if any(not re.fullmatch(r'[A-Za-z0-9_.@-]+', w) for w in args.workers):
        raise ValueError('invalid worker')
    if args.poll_seconds < 10:
        raise ValueError('poll interval too short')
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    remote_root = f'sda-7b-setup/code/sda_oneclick/code/results/{args.run_id}'
    while True:
        states = {}
        for worker in args.workers:
            cmd = (f'if test -f "$HOME/{remote_root}/shard-result.json"; then echo complete; '
                   'else state=$(systemctl is-active sda-distributed-pilot 2>/dev/null || true); '
                   'if test "$state" = inactive || test "$state" = unknown; then '
                   'systemctl --user is-active sda-distributed-pilot 2>/dev/null || true; '
                   'else echo "$state"; fi; fi')
            try:
                result = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
                                         worker, cmd], capture_output=True, text=True, timeout=15)
                states[worker] = result.stdout.strip() if result.returncode == 0 else 'unreachable'
            except subprocess.TimeoutExpired:
                states[worker] = 'unreachable'
        state = {'updated_utc': datetime.now(timezone.utc).isoformat(), 'workers': states,
                 'status': 'waiting'}
        if all(x == 'complete' for x in states.values()):
            state['status'] = 'collecting'
        elif any(x == 'failed' for x in states.values()):
            state['status'] = 'worker_failed'
        (output / 'watch-status.json').write_text(json.dumps(state, indent=2) + '\n')
        print(json.dumps(state), flush=True)
        if state['status'] == 'worker_failed': return 2
        if state['status'] == 'collecting':
            collector = Path(__file__).with_name('collect_distributed_pilot.py')
            cmd = [sys.executable, str(collector), '--run-id', args.run_id,
                   '--workers', *args.workers, '--output', str(output)]
            if args.config:
                cmd.extend(['--config', args.config])
            result = subprocess.run(cmd)
            state['status'] = 'report_ready' if result.returncode in (0, 3) else 'collection_failed'
            state['collector_exit_code'] = result.returncode
            (output / 'watch-status.json').write_text(json.dumps(state, indent=2) + '\n')
            return result.returncode
        time.sleep(args.poll_seconds)


if __name__ == '__main__':
    raise SystemExit(main())
