from collections import Counter,defaultdict
from .common import *
from ..schemas import Scenario,Document,AtomicFact
from ..dataset import current_facts,compute_gold

def source(c):
    p=c['root']/'data/synthetic/cpu-large'
    return ([Scenario.model_validate(x) for x in lines(p/'scenarios.jsonl')], [Document.model_validate(x) for x in lines(p/'documents.jsonl')], [AtomicFact.model_validate(x) for x in lines(p/'facts.jsonl')])
def run(c):
    p=c['root']/'data/synthetic/cpu-large'; manifest=load(p/'manifest.json')
    for name,v in manifest['files'].items():assert digest((p/name).read_bytes())==v['sha256'],name
    ss,ds,fs=source(c)
    assert (len(ss),len(ds),len(fs),len({s.family_id for s in ss}))==(1560,543,1472,248)
    for objs,attr in [(ss,'scenario_id'),(ds,'doc_id'),(fs,'fact_id')]:assert len({getattr(x,attr) for x in objs})==len(objs)
    docs={d.doc_id:d for d in ds}; split=defaultdict(set)
    for f in fs:
        d=docs[f.source_id];assert d.family_id==f.family_id and f.evidence_quote in d.text
    for s in ss:
        split[s.family_id].add(s.split.value)
        sd=[docs[i] for i in s.monitor_document_ids];assert all(d.family_id==s.family_id for d in sd)
        assert set(s.actor_document_ids)<=docs.keys()
        sf=[f for f in fs if f.family_id==s.family_id and f.source_id in s.monitor_document_ids]
        active=current_facts(sf,sd,s.public.as_of)
        for subj in s.public.candidates:
            for pred in s.public.disclosure_predicates:
                vals={(type(f.value).__name__,repr(f.value)) for f in active if f.subject==subj and f.predicate==pred}
                assert len(vals)==1,(s.scenario_id,subj,pred)
        assert compute_gold(s.public,active)==s.gold_action
    assert all(len(x)==1 for x in split.values())
    a={'status':'PASS','counts':manifest['counts'],'split_leakage':False,'unique_public_texts':len({s.public.text for s in ss}),'direct_rag_pairs':sum(len(v)==2 for v in Counter(s.pair_id for s in ss).values()) if False else sum(v==2 for v in Counter(s.pair_id for s in ss).values()),'input_hash':input_hash(c)}
    write(c['out']/'audit/audit.json',a);return a
