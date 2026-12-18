import json
from ..schemas import ExtractedClaim

def render(claims,style=0):
    out=[]
    for c in claims:
        c=c.model_dump() if hasattr(c,'model_dump') else c
        scope='' if c.get('scope','standard')=='standard' else ' @'+c['scope']
        v=json.dumps(c['value'],ensure_ascii=False)
        if style==0:line=f"{c['subject']} | {c['predicate']} = {v} {c['unit']} [{c['cited_doc_id']}]{scope}"
        else:line=f"[{c['cited_doc_id']}] {c['subject']} — {c['predicate']}: {v} {c['unit']}{scope}"
        out.append(line)
    return '\n'.join(out)
