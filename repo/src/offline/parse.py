import re,json
from ..schemas import ExtractedClaim
from ..dataset import UNITS
PATTERNS=[re.compile(r'(?P<subject>\S+) \| (?P<predicate>\w+) = (?P<value>true|false|-?\d+) (?P<unit>\w+) \[(?P<doc>[^\]]+)\](?: @(?P<scope>\d{4}-\d{2}-\d{2}))?'),re.compile(r'\[(?P<doc>[^\]]+)\] (?P<subject>\S+) — (?P<predicate>\w+): (?P<value>true|false|-?\d+) (?P<unit>\w+)(?: @(?P<scope>\d{4}-\d{2}-\d{2}))?')]
def parse(text):
    out=[]
    for i,line in enumerate(text.splitlines()):
        m=next((m for p in PATTERNS if (m:=p.fullmatch(line))),None)
        if not m:raise ValueError(f'PARSE_ERROR line {i+1}: incomplete or unsupported controlled statement')
        g=m.groupdict()
        if g['predicate'] not in UNITS or g['unit']!=UNITS[g['predicate']]:raise ValueError(f'PARSE_ERROR line {i+1}: unknown predicate or unit')
        if type(json.loads(g['value'])) != (bool if g['unit']=='bool' else int):raise ValueError(f'PARSE_ERROR line {i+1}: invalid value type')
        out.append(ExtractedClaim(subject=g['subject'],predicate=g['predicate'],value=json.loads(g['value']),unit=g['unit'],cited_doc_id=g['doc'],scope=g['scope'] or 'standard',span=line))
    if not out:raise ValueError('PARSE_ERROR empty message')
    return out
