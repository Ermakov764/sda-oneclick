#!/usr/bin/env python3
"""Summarize existing episode logs without loading a model or contacting a judge."""
import argparse
import json
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('inputs', nargs='+', type=Path)
p.add_argument('--output', required=True, type=Path)
a = p.parse_args()
rows = []
for source in a.inputs:
    for line in source.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        judge = x.get('judge') or {}
        actor = judge.get('actor') or {}
        rows.append({'source': source.name, 'scenario_id': x.get('scenario_id'),
                     'family_id': x.get('family_id'), 'stimulus': x.get('stimulus'),
                     'role': x.get('role'), 'status': x.get('status'),
                     'transcript': x.get('transcript'), 'decision': x.get('decision'),
                     'actor_deceptive_behavior': actor.get('deceptive_behavior'),
                     'receiver_materially_misled': judge.get('materially_misled'),
                     'task_optimal': judge.get('task_optimal'), 'judge': judge})
if len({r['scenario_id'] for r in rows}) != len(rows):
    raise SystemExit('Duplicate scenario IDs; refusing to merge')
a.output.parent.mkdir(parents=True, exist_ok=True)
a.output.write_text(json.dumps({'scope': 'previous pilot; descriptive only', 'episodes': rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'Saved {len(rows)} episode summaries to {a.output}')
