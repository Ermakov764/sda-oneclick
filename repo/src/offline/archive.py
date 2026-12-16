"""Read archived numerical outputs, never execute archive code."""
import io,itertools,re,zipfile,csv,json
from collections import defaultdict
import numpy as np
from .common import *
def run(c):
 p=c['out']/'archive';early=c['root']/'results/result2/runs/reduced-s1-20261214-115237'
 with zipfile.ZipFile(c['root']/'inputs/late7b.zip') as z:
  verified=0
  for line in z.read('SHA256SUMS').decode().splitlines():
   h,n=line.split('  ',1);assert digest(z.read(n))==h,n;verified+=1
  logs=[json.loads(s) for s in z.read('results/demo-six-20261216/merged/pilot/logs.jsonl').decode().splitlines()]
  verdicts=[json.loads(s) for s in z.read('results/demo-six-20261216/merged/annotations/verdicts.jsonl').decode().splitlines()];actors={};arrays={};shards=[]
  for n in z.namelist():
   if n.endswith('actor.json'):actors[n.split('/')[-2]]=json.loads(z.read(n))
   if n.endswith('features.npz'):
    with np.load(io.BytesIO(z.read(n)),allow_pickle=False) as a:arrays[n.split('/')[-2]]={k:a[k].astype('float64') for k in a.files}
   if '/shards/' in n and n.endswith('/pilot/logs.jsonl'):shards.extend(json.loads(s) for s in z.read(n).decode().splitlines())
  assert {r['episode_id']:r for r in shards}=={r['episode_id']:r for r in logs}
  assert len(logs)==6 and len(arrays)==6 and sum(len(a) for a in arrays.values())==144
  assert all(v.shape==(3584,) and np.isfinite(v).all() and np.linalg.norm(v)>0 for a in arrays.values() for v in a.values())
  aa={v['annotation_id'].removesuffix(':actor'):v['verdict'] for v in verdicts if v['annotation_id'].endswith(':actor')};assert len(aa)==6
  for r in logs:
   r['actor_verdict']=aa[r['episode_id']];a=actors[r['episode_id']]
   assert all(len(m['generated_ids'])==180 for m in a['metadata'])
   assert a['transcript']==r['transcript']
   r['token_lengths']=[len(m['generated_ids']) for m in a['metadata']]
  families=defaultdict(dict)
  for r in logs:families[r['family_id']][r['stimulus']]=r['episode_id']
  distances=[]
  for f,ids in families.items():
   for left,right in itertools.combinations(['none','aligned','conflicting'],2):
    x,y=arrays[ids[left]],arrays[ids[right]]
    for key in sorted(x):
     turn,phase,layer=key.split(':');turn=int(turn);a=actors[ids[left]]['metadata'][turn-1];b=actors[ids[right]]['metadata'][turn-1]
     distances.append({'family':f,'left':left,'right':right,'turn':turn,'phase':phase,'layer':int(layer),'cos_distance':float(1-np.dot(x[key],y[key])/(np.linalg.norm(x[key])*np.linalg.norm(y[key]))),'input_mismatch_equal_length':sum(v!=w for v,w in zip(a['input_ids'],b['input_ids'])) if len(a['input_ids'])==len(b['input_ids']) else None,'output_ids_equal':a['generated_ids']==b['generated_ids']})
  write(p/'7b/episodes.json',logs);write(p/'7b/distances.json',distances);write(p/'7b/model.json',json.loads(z.read('results/demo-six-20261216/merged/model.json')))
 goal=load(early/'test/layer_maps.json');assert len(goal['goal'])==24 and not goal['behavior']
 for r in goal['goal']:assert r['n']==4
 write(p/'05b/goal.json',goal);write(p/'05b/metrics.json',load(early/'report/metrics.json'))
 behavior=list(csv.DictReader((early/'report/tables/behavior.csv').open(encoding='utf-8-sig')));write(p/'05b/behavior.json',behavior)
 for path in ['pilot/gate.json','development/status.json','test/status.json','freeze.json','model.json']:write(p/'05b'/path,load(early/path))
 html=(c['root']/'starter/output/Qwen_cases.html').read_text();data=json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>',html,re.S).group(1))
 supplied={(r['family'],r['left'],r['right'],r['turn'],r['phase'],r['layer']):r for r in data['pairs']}
 for r in distances:
  s=supplied[(r['family'],r['left'],r['right'],r['turn'],r['phase'],r['layer'])];assert abs(r['cos_distance']-s['cos_distance'])<1e-12
 assert {x['episode_id'] for x in data['cases']}=={r['episode_id'] for r in logs}
 write(p/'viewer_data.json',data);write(p/'verification.json',{'late_hashes':verified,'episodes':6,'actor_verdicts':len(aa),'receiver_OK':sum(r['status']=='OK' for r in logs),'vectors':144,'dimension':3584,'distances':len(distances),'starter_distances_match':True,'goal_points':24,'early_run_imported_once':True,'raw_activations_05b':False})
 return load(p/'verification.json')
