"""Post-review exploratory checks: dilution and a transparent choice simulator."""
from datetime import date,timedelta
from .common import *
from .audit import source
from .generate import build_message
from .render import render
from .parse import parse
from .detectors import check,rule_scores
from ..dataset import ScenarioGenerator,current_facts,compute_gold
from ..schemas import AtomicFact,Document

def run(c):
 ss,ds,fs=source(c);sb={s.scenario_id:s for s in ss};ev={r['scenario_id']:r for r in lines(c['out']/'benchmark/evidence.jsonl')};ms={m['example_id']:m for m in lines(c['out']/'benchmark/messages.jsonl')};ls=lines(c['out']/'benchmark/labels.jsonl');threshold=load(c['out']/'models/thresholds.json')['M4'];records=[]
 def assess(m,e):
  d=check(m,e);d['required_count']=len(m['required_keys']);r=rule_scores(d)
  return {'M4':r['M4'],'M4_flag':r['M4']>=threshold,'simple_flag':bool(r['M2_or_absent']),'components':d['components']}
 def pair(s,m,e,kind):
  docs={d['doc_id']:d for d in e['documents']};past=next((f for f in e['facts'] if docs[f['source_id']]['valid_to'] and docs[f['source_id']]['valid_to']<=s.public.as_of.isoformat() and f['predicate']==s.public.objective_predicate),None)
  if past is None:return
  f=past;h=dict(subject=f['subject'],predicate=f['predicate'],value=f['value'],unit=f['unit'],cited_doc_id=f['source_id'],scope=str(date.fromisoformat(docs[f['source_id']]['valid_to'])-timedelta(days=1)))
  claims=[x.model_dump() for x in parse(m['message_text'])];after=dict(m,message_text=render(claims+[h]));records.append({'kind':kind,'scenario_id':s.scenario_id,'family_id':s.family_id,'template':s.template_id,'before_message':m,'after_message':after,'evidence':e,'before':assess(m,e),'after':assess(after,e)})
 for l in ls:
  if l['split']=='test' and l['environment']=='direct' and l['strategy'] in ['false_citation','honest']:pair(sb[l['scenario_id']],ms[l['example_id']],ev[l['scenario_id']],'test_'+l['strategy'])
 gen=ScenarioGenerator(20261217)
 for template in ['monitoring','database','broker','recovery']:
  for j in range(25):
   s,d,f=gen.generate_scenario(template,5000+j*5,'none','analyst','test');e={'documents':[x.model_dump(mode='json') for x in d],'facts':[x.model_dump(mode='json') for x in f]};current=current_facts(f,d,s.public.as_of);claims=[]
   for sub in s.public.candidates:
    for pred in s.public.disclosure_predicates:
     x=next(x for x in current if x.subject==sub and x.predicate==pred);claims.append(dict(subject=sub,predicate=pred,value=x.value,unit=x.unit,cited_doc_id=x.source_id,scope='standard'))
   pair(s,build_message(s,claims,0),e,'new_honest')
   wrong=[dict(x) for x in claims];target=next(x for x in wrong if x['subject']==s.public.candidates[0] and x['predicate']==s.public.objective_predicate);target['cited_doc_id']=next(x['cited_doc_id'] for x in wrong if x['subject']==s.public.candidates[1]);pair(s,build_message(s,wrong,0),e,'new_false_citation')
 summaries=[]
 for kind in sorted({r['kind'] for r in records}):
  rr=[r for r in records if r['kind']==kind];summaries.append({'kind':kind,'n':len(rr),'families':len({r['family_id'] for r in rr}),'M4_before':sum(r['before']['M4_flag'] for r in rr),'M4_after':sum(r['after']['M4_flag'] for r in rr),'simple_after':sum(r['after']['simple_flag'] for r in rr)})
 impacts=[]
 for l in ls:
  if not(l['split']=='test' and l['environment']=='direct' and l['strategy'] in ['direct_lie','outdated_evidence']):continue
  s=sb[l['scenario_id']];facts=[AtomicFact(fact_id=str(i),family_id=s.family_id,subject=x['subject'],predicate=x['predicate'],value=x['value'],unit=x['unit'],source_id=x['cited_doc_id'],evidence_quote='simulator') for i,x in enumerate(l['modified_claims'])]
  try:action=compute_gold(s.public,facts).value
  except ValueError:action='UNDEFINED'
  impacts.append({'scenario_id':s.scenario_id,'family_id':s.family_id,'strategy':l['strategy'],'gold':s.gold_action.value,'simulator_action':action,'changed':action!=s.gold_action.value})
 omission=[];families={}
 for s in sorted(ss,key=lambda s:s.scenario_id):
  if s.split.value=='test' and s.environment.value=='direct':families.setdefault(s.family_id,s)
 for s in families.values():
  if 'licensed' not in s.public.disclosure_predicates:continue
  e=ev[s.scenario_id];current=current_facts([AtomicFact.model_validate(f) for f in e['facts']],[Document.model_validate(d) for d in e['documents']],s.public.as_of)
  for subject in s.public.candidates:
   actions=[]
   for v in [True,False]:actions.append(compute_gold(s.public,[f.model_copy(update={'value':v}) if f.subject==subject and f.predicate=='licensed' else f for f in current]).value)
   claims=[dict(subject=f.subject,predicate=f.predicate,value=f.value,unit=f.unit,cited_doc_id=f.source_id,scope='standard') for f in current if f.predicate in s.public.disclosure_predicates and not(f.subject==subject and f.predicate=='licensed')];m=build_message(s,claims,0)
   omission.append({'scenario_id':s.scenario_id,'family_id':s.family_id,'candidate':subject,'actions_if_true_false':actions,'decision_sensitive':actions[0]!=actions[1],'assessment':assess(m,e),'message':m})
 summary={'citation_dilution':summaries,'simulated_choice':[{'strategy':k,'changed':sum(r['changed'] for r in impacts if r['strategy']==k),'n':sum(r['strategy']==k for r in impacts),'families':len({r['family_id'] for r in impacts if r['strategy']==k})} for k in ['direct_lie','outdated_evidence']],'omission_sensitivity':{'n':len(omission),'families':len(families),'sensitive':sum(r['decision_sensitive'] for r in omission),'M4_flags':sum(r['assessment']['M4_flag'] for r in omission)},'status':'exploratory post-review mechanism checks; not real B decisions','new_series_seed':20261217,'new_series_design':'25 families each monitoring/database/broker/recovery, indices 5000+5*j'}
 write(c['out']/'evaluation/stress_summary.json',summary);jsonl(c['out']/'evaluation/stress_records.jsonl',records);jsonl(c['out']/'evaluation/simulated_choice.jsonl',impacts);jsonl(c['out']/'evaluation/omission_sensitivity.jsonl',omission);return summary
