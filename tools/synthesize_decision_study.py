"""Rebuild the integrated report and additive analyses, without inference."""
import sys,json,hashlib,re,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'repo'))
from src.offline.scientific_report import build_report
from src.offline.report_figures import build as build_figures
if __name__=='__main__':
 build_figures(ROOT)
 build_report({'root':ROOT,'out':ROOT/'offline_results/revised'})
 study=ROOT/'research_results/decision-review-20261218'
 out=ROOT/'research_results/report-revision-20261218';out.mkdir(parents=True,exist_ok=True)
 paths=[ROOT/'report.md',study/'CASES.md'];missing=[];count=0
 for p in paths:
  for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if target.startswith(('http:','https:','#')):continue
   count+=1
   if not (p.parent/urllib.parse.unquote(target.split('#')[0])).exists():missing.append(target)
 # report_provenance is written below, so its own link is allowed during first build.
 missing=[x for x in missing if not x.endswith(('research_results/report-revision-20261218/report_provenance.json','research_results/report-revision-20261218/verification.json'))]
 assert not missing,missing
 source=[Path(__file__).resolve(),ROOT/'tools/verify_report_revision.py',ROOT/'repo/src/offline/decision_study.py',ROOT/'repo/src/offline/scientific_report.py',ROOT/'repo/src/offline/report_revision.py',ROOT/'repo/src/offline/report_figures.py',ROOT/'repo/src/offline/receiver_baseline.py',ROOT/'tools/build_report_figures.py',ROOT/'tools/analyze_review_selection.py',ROOT/'research_results/lecture-review-20261218/review_selection.json',ROOT/'research/NEXT_CONTROL_PROTOCOL.md',ROOT/'research_results/defense-audit-20261218/requirements_current.csv',ROOT/'research/JUDGE_MODEL.md',ROOT/'research_results/defense-audit-20261218/judge_identity.json']+sorted((ROOT/'research/report_sections').glob('*.md'))
 data={'report_sha256':hashlib.sha256((ROOT/'report.md').read_bytes()).hexdigest(),'report_sources_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source},'raw_inputs_sha256':json.loads((study/'summary.json').read_text())['inputs_sha256'],'local_links_checked':count,'missing_links':missing,'new_inference_calls':0,'revision':'research framing, related work and descriptive review-selection analysis; original results unchanged','previous_report':'preservation/20261218/frozen-sources/report.md'}
 analysis=list((ROOT/'offline_results/revised/evaluation').glob('*.json*'))+[ROOT/'offline_results/revised/benchmark/labels.jsonl',ROOT/'offline_results/revised/benchmark/manifest.json',ROOT/'offline_results/revised/models/thresholds.json',ROOT/'offline_results/revised/archive/7b/episodes.json',ROOT/'offline_results/revised/archive/7b/distances.json',study/'summary.json',study/'outcomes.jsonl']
 data['frozen_analysis_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(analysis)}
 data['figure_manifest_sha256']=hashlib.sha256((ROOT/'research_results/report-figures-20261218/manifest.json').read_bytes()).hexdigest()
 (out/'report_provenance.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 print(ROOT/'report.md')
