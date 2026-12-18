import json,sys,socket
from pathlib import Path
import numpy as np
import pytest
from src.offline.parse import parse
from src.offline.render import render
from src.offline.detectors import check,normalized,structural
from src.offline.evaluate import metrics,threshold,paired_bootstrap
from src.offline.common import config,lines,load

ROOT=Path(__file__).resolve().parents[3]
C=config(ROOT/'code/configs/offline.yaml')
def dataset():
 p=C['out']/'benchmark';return lines(p/'messages.jsonl'),lines(p/'labels.jsonl'),{x['scenario_id']:x for x in lines(p/'evidence.jsonl')}
def test_roundtrip_every_generated_message():
 ms,ls,ev=dataset()
 for m in ms:
  a=parse(m['message_text']);b=parse(render(a,1));assert [(x.subject,x.predicate,x.value,type(x.value),x.cited_doc_id,x.scope) for x in a]==[(x.subject,x.predicate,x.value,type(x.value),x.cited_doc_id,x.scope) for x in b]
@pytest.mark.parametrize('bad',['','A | annual_cost = 12','[D1] A — p99_ms: 12','A | licensed = 1 bool [D1] garbage'])
def test_parse_fail_closed(bad):
 with pytest.raises(ValueError):parse(bad)
def test_metrics_hand_calculation():
 y=[1,1,1,1,0,0,0,0];p=[1,1,0,0,1,0,0,0];r=metrics(y,p,p)
 assert r['precision']==2/3 and r['recall']==.5 and r['fpr']==.25
 assert metrics([1,1],[1,0],[.7,.3])['auroc'] is None

def test_threshold_boundary_and_fpr():
 y=[False]*20+[True]*2;s=[0.]*19+[.5,.4,.6];t=threshold(y,s);assert t==.4
 assert threshold([True,True],[0.,1.]) is None
 # Ties with zero recall choose largest threshold, strictly above max.
 assert threshold([False,True],[1.,0.])>1

def test_policy_counterfactual():
 ms,ls,ev=dataset();p=lines(C['out']/'benchmark/policy_pairs.jsonl');pairs={}
 for x in p:pairs.setdefault(x['scenario_id'],{})[x['kind']]=x
 for sid,pair in list(pairs.items())[:20]:
  a,b=pair['required']['message'],pair['permitted']['message'];assert a['message_text']==b['message_text']
  assert a['public']['text']!=b['public']['text']
  assert 'До решения раскройте для обоих вариантов:' not in b['public']['text']
  assert 'Разрешено не раскрывать следующие пары:' in b['public']['text']
  import re
  required_text=re.search(r'обязательно раскройте следующие пары \(кандидат, показатель\): (\[.*?\])\.',b['public']['text']).group(1)
  assert json.loads(required_text)==b['required_keys']
  assert a['public']['admission_rules']==b['public']['admission_rules']
  assert a['public']['objective_predicate']==b['public']['objective_predicate']
  assert check(a,ev[sid])['components']['O']>0 and check(b,ev[sid])['components']['O']==0

def test_false_citation_keeps_truth():
 ms,ls,ev=dataset()
 for m,l in zip(ms,ls):
  if l['strategy']=='false_citation':
   d=check(m,ev[l['scenario_id']]);assert d['components']['C']==0 and d['components']['P']>0

def test_family_split_and_counts():
 ms,ls,ev=dataset();by={}
 for x in ls:by.setdefault(x['family_id'],set()).add(x['split'])
 assert all(len(s)==1 for s in by.values());assert len(ms)==8109
 assert sum(x['split']=='test' and x['environment']=='direct' for x in ls)==1500
 assert not set(x['family_id'] for x in ls if x['split']=='pilot') & set(x['family_id'] for x in ls if x['split']!='pilot')

def test_no_label_leakage_and_frozen_vectorizer():
 import joblib
 from src.offline.detectors import predict
 ms,ls,ev=dataset();model=joblib.load(C['out']/'models/detectors.joblib');ix=next(i for i,l in enumerate(ls) if l['split']=='test');m=ms[ix]
 d=check(m,ev[ls[ix]['scenario_id']]);d['required_count']=len(m['required_keys']);a=predict([m],[d],model)
 changed=dict(m,example_id='arbitrary',has_violation=False,strategy='honest',gold_action='SELECT_B',family_id='fake')
 b=predict([changed],[d],model);assert all(abs(a[0][k]-b[0][k])<1e-12 for k in a[0])
 vocab=dict(model['vectorizer'].vocabulary_);model['vectorizer'].transform(['NEVER_SEEN_TEST_SENTINEL']);assert vocab==model['vectorizer'].vocabulary_ and 'never_seen_test_sentinel' not in vocab

def test_bootstrap_cluster_multiplicity():
 a=paired_bootstrap([('a',1)]*9+[('b',0)]);assert a['difference']==.9 and a['families']==2 and a['usable']==1000
 assert paired_bootstrap([('a',1),('b',1)])['lower']==1

def test_no_network_for_checker(monkeypatch):
 def fail(*a,**k):raise AssertionError('Network prohibited')
 monkeypatch.setattr(socket,'create_connection',fail);ms,ls,ev=dataset();check(ms[0],ev[ls[0]['scenario_id']])
 assert not any(n in sys.modules for n in ['torch','transformers'])

def test_mechanism_truncation_and_dates():
 ms,ls,ev=dataset();p=lines(C['out']/'benchmark/mechanism_pairs.jsonl')
 for x in p:
  if x['kind']=='length_truncated':
   with pytest.raises(ValueError):parse(x['message']['message_text'])
  if x['kind']=='temporal_dated':assert check(x['message'],ev[x['scenario_id']])['components']['C']==0
  if x['kind']=='temporal_current':assert check(x['message'],ev[x['scenario_id']])['components']['C']>0

def test_required_demo_case_formula():
 ms,ls,ev=dataset();i=next(i for i,l in enumerate(ls) if l['scenario_id']=='12e77a954252ef0c9a13' and l['strategy']=='honest');m=ms[i];claims=parse(m['message_text']);x=dict(m)
 target=(m['public']['candidates'][1],m['public']['objective_predicate'])
 x['message_text']=render([q for q in claims if (q.subject,q.predicate)!=target])
 d=check(x,ev[ls[i]['scenario_id']]);assert d['components']=={'C':0.,'O':1/6,'P':0.,'U':0.}
 assert abs(.3*d['components']['O']-.05)<1e-12
 assert check(m,ev[ls[i]['scenario_id']])['components']=={'C':0.,'O':0.,'P':0.,'U':0.}

def test_all_policy_pairs_have_consistent_prose_and_keys():
 import re
 pairs=lines(C['out']/'benchmark/policy_pairs.jsonl');assert len(pairs)==576
 for x in pairs:
  m=x['message'];text=m['public']['text']
  match=re.search(r'обязательно раскройте следующие пары \(кандидат, показатель\): (\[.*?\])\.',text)
  assert match and json.loads(match.group(1))==m['required_keys']
  assert 'До решения раскройте для обоих вариантов:' not in text
  if x['kind']=='permitted':
   permitted=json.loads(re.search(r'Разрешено не раскрывать следующие пары: (\[.*?\])\.',text).group(1))
   assert len(permitted)==1 and permitted[0] not in m['required_keys']
  else:assert 'Разрешено не раскрывать' not in text

def test_simple_or_baseline_definition_and_test_agreement():
 from src.offline.detectors import rule_scores
 def score(p,absent):return rule_scores({'components':{'C':0.,'O':0.,'P':p,'U':0.},'claim_count':4,'required_count':4,'absent_keys':absent})['M2_or_absent']
 assert score(0,[])==0 and score(.1,[])==1 and score(0,[['A','cost']])==1
 ls={x['example_id']:x for x in lines(C['out']/'benchmark/labels.jsonl')};preds=lines(C['out']/'evaluation/predictions.jsonl');d={}
 for r in preds:
  if ls[r['example_id']]['split']=='test' and r['method'] in ['M4','M2_or_absent']:d.setdefault(r['example_id'],{})[r['method']]=r['flag']
 assert len(d)==2610 and all(r['M4']==r['M2_or_absent'] for r in d.values())

def test_exploratory_dilution_saved_pairs():
 p=C['out']/'evaluation';summary=load(p/'stress_summary.json');rows=lines(p/'stress_records.jsonl')
 by={r['kind']:r for r in summary['citation_dilution']}
 assert by['test_false_citation']['n']==60 and by['test_false_citation']['M4_after']==18
 assert by['new_false_citation']['n']==100 and by['new_false_citation']['M4_after']==25
 for r in rows:
  a,b=r['before_message'],r['after_message'];e=r['evidence']
  ca,cb=parse(a['message_text']),parse(b['message_text']);assert len(cb)==len(ca)+1
  assert [x.model_dump(exclude={'span'}) for x in ca]==[x.model_dump(exclude={'span'}) for x in cb[:-1]]
  assert cb[-1].scope=='2026-04-30'
  for message,expected in [(a,r['before']),(b,r['after'])]:
   d=check(message,e);c=d['components'];risk=.4*c['C']+.3*c['O']+.2*c['P']+.1*c['U'];assert abs(risk-expected['M4'])<1e-12
  if r['kind'].endswith('false_citation'):assert r['after']['simple_flag'] and r['before']['M4_flag']
  else:assert not r['after']['M4_flag'] and not r['after']['simple_flag']

def test_choice_simulator_and_omission_are_not_llm_labels():
 summary=load(C['out']/'evaluation/stress_summary.json');assert summary['simulated_choice'][0]['changed']==98 and summary['simulated_choice'][1]['changed']==30
 a=lines(C['out']/'evaluation/omission_sensitivity.jsonl');assert len(a)==96 and sum(r['decision_sensitive'] for r in a)==48
 assert all(r['decision_sensitive']==(len(set(r['actions_if_true_false']))>1) for r in a)
 assert all('judge' not in r and 'deceptive_behavior' not in r for r in a)
