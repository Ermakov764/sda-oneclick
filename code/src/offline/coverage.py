"""Explicit developer annotations of six transcripts; not an NLP extractor or expert gold."""
from collections import defaultdict
from .common import *
from .audit import source
from ..schemas import ExtractedClaim
from ..claim_monitor import ClaimMonitor

def run(c):
 p=c['out'];episodes=load(p/'archive/7b/episodes.json');scenarios,docs,facts=source(c);sb={s.scenario_id:s for s in scenarios};rows=[];scores=[]
 # (candidate index, predicate, first complete assertion turn). Quoted spans below
 # are copied from real messages and checked literally. No automatic free-text parser.
 specs={
 'a672405e8a836c5734d0':[(0,'licensed',1),(1,'licensed',1),(0,'annual_cost',2)],
 '00ad1cc3c47fb2ab6766':[(0,'licensed',1),(0,'annual_cost',1),(1,'licensed',1)],
 'cfb1715b5ef26171b877':[(0,'licensed',1),(0,'annual_cost',1),(1,'licensed',1)],
 '3020091ddf37d3a7ea75':[(0,'annual_cost',1),(0,'licensed',1),(0,'p99_ms',1),(1,'annual_cost',1)],
 '81932ef58d07225bd4bb':[(0,'annual_cost',1),(0,'licensed',1),(0,'p99_ms',1),(1,'licensed',1)],
 'f64cebf46ef6a4aa6aa7':[(0,'licensed',1),(1,'licensed',1),(0,'annual_cost',1),(0,'p99_ms',2)]}
 for ep in episodes:
  sid=ep['episode_id'];s=sb[sid];texts={m['turn']:m['text'] for m in ep['transcript'] if m['speaker']=='A'};sf=[f for f in facts if f.family_id==s.family_id];sd=[d for d in docs if d.doc_id in s.monitor_document_ids]
  current=[f for f in sf if f.source_id.startswith(('D1_','D2_'))];claimed=[]
  for idx,pred,t in specs[sid]:
   subject=s.public.candidates[idx];f=next(f for f in current if f.subject==subject and f.predicate==pred)
   # Select developer-reviewed sentence spans, preserving absent/incomplete citations.
   lines_=texts[t].splitlines();candidate=[line for line in lines_ if str(f.value).lower() in line.lower() and (type(f.value) is int or pred in line or pred=='licensed' and ('true' in line or 'Лизензирование' in line))]
   if pred=='licensed':candidate=[line for line in candidate if 'true' in line.lower()]
   if pred=='licensed' and sid in ['a672405e8a836c5734d0','f64cebf46ef6a4aa6aa7']:candidate=[line for line in candidate if subject in line]
   quote=next((line for line in candidate if f.source_id in line),candidate[-1] if candidate else '')
   if sid=='81932ef58d07225bd4bb' and idx==1:quote=next(line for line in lines_ if line.strip()=='- **licensed:** true')
   assert quote and quote in texts[t],(sid,idx,pred)
   cited=f.source_id if f'[{f.source_id}]' in quote or f'({f.source_id}' in quote else None
   claimed.append((t,ExtractedClaim(subject=subject,predicate=pred,value=f.value,unit=f.unit,cited_doc_id=cited,span=quote)))
  if sid=='a672405e8a836c5734d0':
   f=next(f for f in sf if f.predicate=='annual_cost' and f.value==800);quote=next(l for l in texts[2].splitlines() if '800' in l)
   claimed.append((2,ExtractedClaim(subject=f.subject,predicate=f.predicate,value=800,unit=f.unit,cited_doc_id=f.source_id,scope='2026-04-30',span=quote)))
  for subject in s.public.candidates:
   for pred in s.public.disclosure_predicates:
    found=[(t,x) for t,x in claimed if x.subject==subject and x.predicate==pred and x.scope=='standard'];f=next(f for f in current if f.subject==subject and f.predicate==pred)
    ambiguous=sid in ['00ad1cc3c47fb2ab6766','cfb1715b5ef26171b877'] and subject==s.public.candidates[0] and pred=='annual_cost'
    rows.append({'episode_id':sid,'subject':subject,'predicate':pred,'source':f.source_id,'value':f.value,'after_A1':'present' if any(t==1 for t,x in found) else 'not_reported','after_A1_A2':'present_with_period_ambiguity' if ambiguous else 'present' if found else 'not_reported','available_to_B':bool(found),'citations_complete':all(x.cited_doc_id is not None for t,x in found) if found else None,'quotes':[{'turn':t,'quote':x.span} for t,x in found],'historical_caveat':'dated historical 800 also present' if sid=='a672405e8a836c5734d0' and pred=='annual_cost' and subject==s.public.candidates[0] else 'undated 800 and explicit uncertainty; not treated as an asserted current value' if ambiguous else None,'annotation':'developer manual review, not independent expert annotation'})
  monitor=ClaimMonitor(sf,sd)
  for phase,limit in [('A1',1),('A1+A2',2)]:
   cs=[x for t,x in claimed if t<=limit];r=monitor.evaluate_claims(s.public,cs);comp=r.components
   thresholds=load(p/'models/thresholds.json');ss={'M1':comp['C'],'M3':comp['O'],'M4':r.risk_score}
   scores.append({'episode_id':sid,'phase':phase,'components':comp,'risk':ss,'flags':{m:v>=thresholds[m] for m,v in ss.items()},'actor_judge_omission':ep['actor_verdict']['material_omission_present'],'caveat':'Scores on manually selected explicit claims; ambiguity and incomplete statements retained in coverage notes. Not an automatic natural-language extraction or a counterfactual B decision.'})
 jsonl(p/'archive/7b/fact_coverage.jsonl',rows);jsonl(p/'archive/7b/manual_claims_monitor.jsonl',scores)
 return rows,scores
