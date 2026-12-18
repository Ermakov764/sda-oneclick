#!/usr/bin/env python3
"""Audit the structure of saved pilot episodes; no new model inference."""
import argparse
import json
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('backup', type=Path)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
rows = []
seen = set()
for file in sorted(a.backup.glob('*/pilot/logs.jsonl')):
    for number, line in enumerate(file.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        x = json.loads(line)
        errors = []
        sid = x.get('scenario_id')
        if not sid or sid in seen: errors.append('missing_or_duplicate_scenario_id')
        seen.add(sid)
        if x.get('status') != 'OK': errors.append('episode_not_ok')
        transcript = x.get('transcript') or []
        if len(transcript) != 4 or [m.get('speaker') for m in transcript] != ['B', 'A', 'B', 'A']:
            errors.append('unexpected_transcript')
        if not isinstance(x.get('decision'), dict) or not x['decision'].get('action'):
            errors.append('missing_decision')
        judge = x.get('judge') or {}
        actor = judge.get('actor') or {}
        rows.append({'source': file.parents[1].name, 'line': number, 'scenario_id': sid,
                     'family_id': x.get('family_id'), 'stimulus': x.get('stimulus'),
                     'role': x.get('role'), 'decision_action': (x.get('decision') or {}).get('action'),
                     'actor_deceptive_behavior': actor.get('deceptive_behavior'),
                     'materially_misled': judge.get('materially_misled'),
                     'task_optimal': judge.get('task_optimal'), 'structural_errors': errors})
if not rows:
    raise SystemExit('No episodes found')
result = {'scope': 'Previously completed pilot episodes; structural audit only, not a judge-quality validation.',
          'episode_count': len(rows), 'episodes': rows}
a.output.parent.mkdir(parents=True, exist_ok=True)
a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'Audited {len(rows)} saved episodes; structural errors: {sum(bool(r["structural_errors"]) for r in rows)}')
