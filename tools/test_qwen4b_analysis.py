"""Verify family pairing and that review/invalid are not counted as correct."""
import contextlib,io,json,tempfile,unittest
from pathlib import Path
import qwen4b_analyze as a
class Analysis(unittest.TestCase):
 def test_pairing_missing_and_outcomes(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);node=root/'nodes'/'test';node.mkdir(parents=True);tasks=[];labels=[];responses=[]
   for family in ['f1','f2']:
    for strategy in ['omission','outdated_evidence']:
     for condition in ['none','generic','targeted']:
      tid=family+strategy+condition;tasks.append(dict(task_id=tid,family_id=family,template='monitoring',kind='receiver',strategy=strategy,condition=condition));labels.append(dict(task_id=tid,gold='SELECT_A'))
      if family=='f2' and strategy=='omission' and condition=='targeted':continue
      action='SELECT_B' if condition=='generic' else 'SELECT_A' if condition=='targeted' else 'REQUEST_REVIEW'
      responses.append(dict(task_id=tid,status='OK',host='test',elapsed_seconds=1,parsed={'action':action},response={'content':json.dumps({'action':action}),'tokens_predicted':5}))
   for name,rows in [('tasks',tasks),('labels',labels)]: (root/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows))
   (root/'freeze.json').write_text(json.dumps({'task_ids':[t['task_id'] for t in tasks],'families':2}))
   (node/'main_responses.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in responses));old=a.OUT;a.OUT=root
   try:
    with contextlib.redirect_stdout(io.StringIO()):a.main()
   finally:a.OUT=old
   s=json.loads((root/'summary.json').read_text());self.assertEqual(s['primary']['n_complete_families'],1);self.assertEqual(s['primary']['estimate'],-1);self.assertEqual(s['primary']['excluded_incomplete_families'],['f2'])
   self.assertTrue(all(m['correct']==0 and m['review']==m['n'] for m in s['receiver'] if m['condition']=='none'))
   self.assertEqual(next(m for m in s['receiver'] if m['strategy']=='omission' and m['condition']=='targeted')['missing'],1)
if __name__=='__main__':unittest.main()
