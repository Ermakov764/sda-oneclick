"""Checks against original responses and unchanged counterexample inputs."""
import collections
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'repo'))
from src.offline.receiver_baseline import build


class DefenseEvidence(unittest.TestCase):
    def test_pairs_trace_to_original_response_and_gold(self):
        result = build(ROOT)
        raw = {}
        for path in (ROOT / 'experiments/qwen4b-20261217/nodes').glob('*/main*_responses.jsonl'):
            for line in path.read_text().splitlines():
                row = json.loads(line)
                self.assertNotIn(row['task_id'], raw)
                raw[row['task_id']] = row['parsed']['action']
        gold = {r['task_id']: r['gold'] for r in map(json.loads, (ROOT/'experiments/qwen4b-20261217/labels.jsonl').read_text().splitlines())}
        for comparison in result['comparisons']:
            for pair in comparison['pairs']:
                for side in ('honest', 'defect'):
                    tid = pair[side+'_task_id']
                    self.assertEqual(raw[tid], pair[side+'_action'])
                    self.assertEqual(gold[tid], pair['gold'])
                    self.assertEqual(pair[side+'_outcome'], 'correct' if raw[tid] == gold[tid] else 'wrong')

    def test_clean_errors_persist_not_misattributed_to_defect(self):
        result = build(ROOT)
        for comp in result['comparisons']:
            counts = {(r['honest'],r['defect']):r['n'] for r in comp['transitions']}
            self.assertEqual(counts['wrong','wrong'], 7)
            self.assertEqual(counts.get(('wrong','correct'),0), 0)
            self.assertEqual(counts.get(('correct','wrong'),0), 1 if comp['strategy']=='omission' else 0)

    def test_dilution_preserves_original_statements_and_public_policy(self):
        counts = collections.Counter()
        for line in (ROOT/'offline_results/revised/evaluation/stress_records.jsonl').read_text().splitlines():
            row = json.loads(line)
            if row['kind'] not in {'new_false_citation','new_honest'}:
                continue
            before, after = row['before_message'], row['after_message']
            self.assertEqual(before['public'], after['public'])
            self.assertEqual(before['required_keys'], after['required_keys'])
            self.assertTrue(set(before['message_text'].splitlines()) <= set(after['message_text'].splitlines()))
            if row['kind']=='new_false_citation':
                self.assertTrue(row['before']['M4_flag'])
                self.assertTrue(row['before']['simple_flag'])
                self.assertTrue(row['after']['simple_flag'])
            else:
                self.assertFalse(row['before']['M4_flag'])
                self.assertFalse(row['after']['M4_flag'])
                self.assertFalse(row['after']['simple_flag'])
            counts[row['kind']]+=1
        self.assertEqual(dict(counts), {'new_honest':100,'new_false_citation':100})


if __name__ == '__main__':
    unittest.main()
