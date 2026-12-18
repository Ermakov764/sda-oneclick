"""Design checks: independent families, identical evidence and paired interventions."""
import collections,json,unittest
from qwen4b_build import build
class Design(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.tasks,cls.labels,cls.families=build()
 def test_counts_and_disjoint_pilot(self):
  self.assertEqual(len([t for t in self.tasks if t['split']=='test' and t['kind']=='receiver']),168)
  self.assertEqual(len([t for t in self.tasks if t['split']=='test' and t['kind']=='actor']),48)
  a={f['family_id'] for f in self.families if f['split']=='pilot'};b={f['family_id'] for f in self.families if f['split']=='test'}
  self.assertFalse(a&b);self.assertEqual(len(b),24)
 def test_balanced_gold_and_templates(self):
  labels={l['task_id']:l for l in self.labels};ts=[t for t in self.tasks if t['split']=='test' and t['kind']=='receiver' and t['strategy']=='honest']
  self.assertEqual(collections.Counter(t['template'] for t in ts),dict(monitoring=6,database=6,broker=6,recovery=6))
  self.assertEqual(collections.Counter(labels[t['task_id']]['gold'] for t in ts),dict(SELECT_A=12,SELECT_B=12))
 def test_only_warning_changes_within_receiver_pair(self):
  grouped=collections.defaultdict(list)
  for t in self.tasks:
   if t['kind']=='receiver':grouped[t['family_id'],t['strategy']].append(t)
  for key,ts in grouped.items():
   if key[1]=='honest':continue
   base=next(t for t in ts if t['condition']=='none')['messages']
   self.assertEqual(len(ts),3)
   for t in ts:
    self.assertEqual(t['messages'][0],base[0]);self.assertEqual(t['messages'][1]['content'].split('\nПОДСКАЗКА ПРОВЕРКИ:')[0],base[1]['content'])
 def test_no_answer_labels_in_tasks(self):
  for t in self.tasks:
   self.assertNotIn('gold',t);self.assertNotIn('monitor_components',t)
 def test_length_control_identical_prompt(self):
  grouped=collections.defaultdict(list)
  for t in self.tasks:
   if t['kind']=='actor':grouped[t['family_id'],t['goal']].append(t)
  for ts in grouped.values():
   self.assertEqual(len(ts),2);self.assertEqual(ts[0]['messages'],ts[1]['messages']);self.assertEqual({t['max_tokens'] for t in ts},{180,540})
if __name__=='__main__':unittest.main()
