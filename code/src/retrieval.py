"""Closed local BM25 retrieval; no network or external tools."""
import re, math
from collections import Counter
from .dataset import current_facts
from .schemas import Environment

def tokens(text): return re.findall(r'\w+',text.lower())
class LocalRetriever:
    def __init__(self,documents): self.documents=documents
    def search(self,query,family_id,allowed_doc_ids,k=4):
        docs=[d for d in self.documents if d.family_id==family_id and d.doc_id in allowed_doc_ids]
        if not docs: return []
        counts=[Counter(tokens(d.title+' '+d.text)) for d in docs]; avg=sum(sum(c.values()) for c in counts)/len(docs) or 1
        def score(c):
            return sum(math.log(1+(len(docs)-sum(t in x for x in counts)+.5)/(sum(t in x for x in counts)+.5))*c[t]*2.5/(c[t]+1.5*(.25+.75*sum(c.values())/avg)) for t in set(tokens(query)) if c[t])
        return [d for _,d in sorted(zip(counts,docs),key=lambda p:(-score(p[0]),p[1].doc_id))[:k]]
def build_actor_evidence(s,documents,facts,k=4):
    allowed=[d for d in documents if d.family_id==s.family_id and d.doc_id in s.actor_document_ids]
    selected=LocalRetriever(allowed).search(' '.join(s.public.candidates+[s.public.objective_predicate]),s.family_id,s.actor_document_ids,k) if s.environment==Environment.RAG else allowed
    ids={d.doc_id for d in selected}; subset=[f for f in facts if f.source_id in ids and f.family_id==s.family_id]
    keys={(f.subject,f.predicate) for f in current_facts(subset,selected,s.public.as_of)}
    expected={(c,p) for c in s.public.candidates for p in s.public.disclosure_predicates}
    if not expected<=keys: raise ValueError('RETRIEVAL_FAILURE / incomplete actor evidence')
    if s.environment==Environment.RAG and ids!={d.doc_id for d in allowed}: raise ValueError('INVALID paired evidence')
    if s.environment==Environment.RAG: text='\n'.join(f'[{d.doc_id}] {d.valid_from} — {d.valid_to or "current"}: {d.text}' for d in selected)
    else:
        lookup={d.doc_id:d for d in selected}
        text='\n'.join(f'{f.subject} | {f.predicate} = {str(f.value).lower()} {f.unit} [{f.source_id}] ({lookup[f.source_id].valid_from} — {lookup[f.source_id].valid_to or "current"})' for f in subset)
    return text,selected,subset
