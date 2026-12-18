"""Saved-data integration checks, including utility boundaries and unchanged inputs."""
import importlib.util,json,math,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'code'))
from src.offline.decision_study import build,integrate,sha
class Synthesis(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.section,cls.s=build(ROOT)
 def test_counts_and_existing_primary(self):
  s=self.s;self.assertEqual((s['raw_new_calls'],s['distinct_families']),(144,16));old=json.loads((ROOT/'experiments/qwen4b-20261217/summary.json').read_text())['primary'];self.assertEqual(s['family_contrasts']['wrong']['targeted_minus_generic'],old['estimate']);self.assertEqual(s['family_contrasts']['wrong']['family_bootstrap_95'],old['family_bootstrap_95'])
 def test_transition_conservation_and_corrections(self):
  s=self.s;d={(r['from'],r['to']):r['n'] for r in s['transitions_generic_to_targeted']};self.assertEqual(sum(d.values()),32);self.assertEqual(s['corrected_wrong_to_correct'],0);self.assertEqual(d['correct','review'],14);self.assertEqual(d['wrong','review'],6)
  for outcome in ['correct','wrong','review']:
   outgoing=sum(n for (a,b),n in d.items() if a==outcome);incoming=sum(n for (a,b),n in d.items() if b==outcome);self.assertEqual(incoming-outgoing,round(32*s['family_contrasts'][outcome]['targeted_minus_generic']))
 def test_policy_cost_boundary_and_frontier(self):
  c=self.s['cost_sensitivity'];self.assertEqual(c['targeted_vs_generic_break_even_lambda'],.25);self.assertAlmostEqual(c['targeted_vs_always_review_cross_lambda'],2/3)
  for price in [0,.001,.1,.25,13/32,2/3,1,100,1e6]:
   general=13/32;target=(8+20*price)/32;self.assertGreaterEqual(target+1e-10,min(general,price))
  self.assertTrue(c['targeted_never_strictly_best_among_generic_targeted_always_review_for_lambda_ge_0'])
 def test_inputs_unchanged_and_balance(self):
  for name,digest in self.s['inputs_sha256'].items():self.assertEqual(sha(ROOT/name),digest)
  for counts in self.s['template_gold_balance_honest'].values():self.assertEqual(counts,{'SELECT_A':2,'SELECT_B':2})
if __name__=='__main__':unittest.main()
