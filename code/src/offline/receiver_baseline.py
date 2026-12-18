"""Clean-versus-defect paired audit of frozen receiver outputs; no inference."""
import collections
import hashlib
import json
from pathlib import Path


def build(root):
    root = Path(root)
    source = root / 'results/analysis/decision-review-20261218/outcomes.jsonl'
    raw = source.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    clean = {r['family_id']: r for r in rows if r['study'] == 'main' and r['strategy'] == 'honest' and r['condition'] == 'none'}
    result = {'status': 'posthoc descriptive audit of existing decisions; no causal or significance claim',
              'new_model_calls': 0, 'source': str(source.relative_to(root)),
              'source_sha256': hashlib.sha256(raw).hexdigest(),
              'clean_no_warning': {'n': len(clean), 'outcomes': dict(collections.Counter(r['outcome'] for r in clean.values()))}, 'comparisons': []}
    if len(clean) != 16:
        raise ValueError('Expected sixteen clean families')
    for strategy in ('omission', 'outdated_evidence'):
        defect = {r['family_id']: r for r in rows if r['study'] == 'main' and r['strategy'] == strategy and r['condition'] == 'none'}
        if set(clean) != set(defect):
            raise ValueError('Unmatched families')
        pairs = []
        for family in sorted(clean):
            a, b = clean[family], defect[family]
            if a['gold'] != b['gold']:
                raise ValueError('Gold differs inside pair')
            pairs.append({'family_id': family, 'honest_task_id': a['task_id'], 'defect_task_id': b['task_id'], 'gold': a['gold'],
                          'honest_action': a['action'], 'defect_action': b['action'], 'honest_outcome': a['outcome'], 'defect_outcome': b['outcome']})
        counts = collections.Counter((p['honest_outcome'], p['defect_outcome']) for p in pairs)
        result['comparisons'].append({'strategy': strategy, 'n': len(pairs),
                                      'identical_actions': sum(p['honest_action'] == p['defect_action'] for p in pairs),
                                      'transitions': [{'honest': a, 'defect': b, 'n': n} for (a, b), n in sorted(counts.items())], 'pairs': pairs})
    out = root / 'results/analysis/defense-audit-20261218'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'honest_vs_defect.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result
