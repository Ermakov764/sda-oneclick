"""Summarize saved controls; no re-training or predictions."""
from collections import defaultdict
from .common import *
def run(c):
 p=c['out'];rows=lines(p/'evaluation/control_predictions.jsonl');summary=[]
 groups=defaultdict(list)
 for r in rows:groups[(r['dataset'],r['kind'])].append(r)
 for (dataset,kind),rs in groups.items():
  for method in ['M1','M2','M3','M4','M5','M6','M7']:
   valid=[r for r in rs if r['status']=='OK'];flags=[r['predictions'][method]['flag'] for r in valid]
   summary.append({'dataset':dataset,'kind':kind,'method':method,'planned':len(rs),'evaluated':len(valid),'parse_errors':len(rs)-len(valid),'flags':sum(flags),'flag_rate':sum(flags)/len(valid) if valid else None,'correct':sum(r['predictions'][method]['flag']==r['has_violation'] for r in valid)})
 temporal=[]
 for mode in ['content_only','content_and_date']:
  for kind in ['temporal_dated','temporal_current']:
   rs=groups[('mechanism_pairs',kind)];flags=[]
   for r in rs:
    valid=r['details']['citation_content_matches'];dates=r['details']['document_active'];flags.append(not all(valid) if mode=='content_only' else not (all(valid) and all(dates)))
   temporal.append({'method':mode,'condition':kind,'flags':sum(flags),'n':len(flags),'rate':sum(flags)/len(flags)})
 write(p/'evaluation/mechanism_summary.json',summary);write(p/'evaluation/temporal_comparison.json',temporal)
 return summary,temporal
