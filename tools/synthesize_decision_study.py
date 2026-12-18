"""Rebuild the integrated report and additive analyses, without inference."""
import sys,json,hashlib,re,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'repo'))
from src.offline.scientific_report import build_report
if __name__=='__main__':
 build_report({'root':ROOT,'out':ROOT/'offline_results/revised'})
 out=ROOT/'research_results/decision-review-20261218';paths=[ROOT/'report.md',out/'CASES.md'];missing=[];count=0
 for p in paths:
  for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if target.startswith(('http:','https:','#')):continue
   count+=1
   if not (p.parent/urllib.parse.unquote(target.split('#')[0])).exists():missing.append(target)
 # report_provenance is written below, so its own link is allowed during first build.
 missing=[x for x in missing if not x.endswith('research_results/decision-review-20261218/report_provenance.json')]
 assert not missing,missing
 source=[Path(__file__).resolve(),ROOT/'repo/src/offline/decision_study.py',ROOT/'repo/src/offline/scientific_report.py']
 data={'report_sha256':hashlib.sha256((ROOT/'report.md').read_bytes()).hexdigest(),'report_sources_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source},'raw_inputs_sha256':json.loads((out/'summary.json').read_text())['inputs_sha256'],'local_links_checked':count,'missing_links':missing,'new_inference_calls':0}
 (out/'report_provenance.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 print(ROOT/'report.md')
