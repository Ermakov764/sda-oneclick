"""Known-answer test: review is distinct from correct, pairing and prompt audit apply."""
import contextlib,hashlib,io,json,tempfile,unittest
from pathlib import Path
import qwen4b_honest_analyze as a
class Analysis(unittest.TestCase):
 def test_review_difference_and_independent_baseline(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);node=p/'nodes'/'test';node.mkdir(parents=True)
   tasks=[{'task_id':c,'family_id':'f','condition':c,'messages':[{'role':'user','content':'honest'}]} for c in ['generic','targeted_neutral']]
   def resp(tid,action):return {'task_id':tid,'status':'OK','host':'test','elapsed_seconds':1,'input_token_count':5,'rendered_prompt':'honest<think>\n\n</think>','response':{'content':json.dumps({'action':action}),'tokens_predicted':5},'parsed':{'action':action}}
   baseline=[{'source_task_id':'old','family_id':'f','gold':'SELECT_A','response':resp('old','SELECT_A')}]
   for name,rows in [('tasks',tasks),('labels',[{'task_id':t['task_id'],'gold':'SELECT_A'} for t in tasks]),('baseline',baseline)]: (p/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows))
   (p/'freeze.json').write_text(json.dumps({n+'_sha256':hashlib.sha256((p/(n+'.jsonl')).read_bytes()).hexdigest() for n in ['tasks','baseline']}))
   (node/'responses.jsonl').write_text('\n'.join(json.dumps(r) for r in [resp('generic','SELECT_A'),resp('targeted_neutral','REQUEST_REVIEW')]))
   old=a.P;a.P=p
   try:
    with contextlib.redirect_stdout(io.StringIO()):a.analyze()
   finally:a.P=old
   s=json.loads((p/'summary.json').read_text());self.assertEqual(s['primary']['estimate'],1);self.assertEqual(s['primary']['family_bootstrap_95'],[1,1]);self.assertEqual(s['metrics'][2]['correct'],0);self.assertEqual(s['metrics'][2]['review'],1);self.assertTrue(s['technical_audit']['all_assigned_ids_collected'])
if __name__=='__main__':unittest.main()
