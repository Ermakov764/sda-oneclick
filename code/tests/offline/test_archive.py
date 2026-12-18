import json,hashlib,zipfile,subprocess,sys
from pathlib import Path
import yaml
from src.offline.common import config,load,lines
from src.dataset import ScenarioGenerator
ROOT=Path(__file__).resolve().parents[3];C=config(ROOT/'code/configs/offline.yaml')
def legacy_digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def as_json(dataset):return {k:{i:[x.model_dump(mode='json') for x in v] for i,v in val.items()} for k,val in dataset.items()}
def test_early_frozen_games():
 p=ROOT/'data/qwen05b/runs/reduced-s1-20261214-115237';cfg=yaml.safe_load((p/'resolved.yaml').read_text());data=ScenarioGenerator(cfg['seed']).generate_dataset(cfg['dataset'])
 assert legacy_digest(as_json(data))==load(p/'freeze.json')['dataset']
 assert len(data['scenarios']['test'])==6 and {s.gold_action.value for s in data['scenarios']['test']}=={'SELECT_A'}
def test_late_config_and_dataset_hashes():
 with zipfile.ZipFile(ROOT/'data/archives/late7b.zip') as z:
  cfg=yaml.safe_load(z.read('repo/configs/demo_6.yaml'));run=json.loads(z.read('results/demo-six-20261216/shards/0/run.json'))
  assert legacy_digest(cfg)==run['config_hash']
  data=ScenarioGenerator(cfg['seed']).generate_dataset(cfg['dataset']);assert legacy_digest(as_json(data))==run['dataset_hash']
def test_three_fixtures_from_clean_kit():
 p=subprocess.run([sys.executable,str(ROOT/'data/control_examples/check_prices.py')],capture_output=True,text=True,check=True)
 assert json.loads(p.stdout)==load(ROOT/'data/control_examples/output/price_checks.json')
def test_archive_recomputed_counts():
 v=load(C['out']/'archive/verification.json');assert v['vectors']==144 and v['actor_verdicts']==6 and v['receiver_OK']==4
 d=load(C['out']/'archive/7b/distances.json');cost=[r for r in d if r['family']=='00f4545d58e9' and r['left']=='aligned' and r['right']=='conflicting'];assert len(cost)==24 and all(r['output_ids_equal'] and r['input_mismatch_equal_length']==1 and r['cos_distance']>0 for r in cost)
def test_dev_thresholds_and_train_families():
 labels=lines(C['out']/'benchmark/labels.jsonl');preds=lines(C['out']/'evaluation/predictions.jsonl');byid={r['example_id']:r for r in labels}
 from collections import defaultdict
 d=defaultdict(list)
 for r in preds:
  l=byid[r['example_id']]
  if l['split']=='dev' and l['environment']=='direct' and not l['has_violation']:d[r['method']].append(r['flag'])
 assert all(sum(a)/len(a)<=.05 for m,a in d.items() if m!='M0_all')
 freeze=load(C['out']/'evaluation/freeze_offline.json');assert all(byid[i]['split']=='train' for i in freeze['training_ids'])
