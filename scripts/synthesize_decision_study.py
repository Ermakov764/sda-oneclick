"""Rebuild the integrated report and additive analyses, without inference."""
import sys,json,hashlib,re,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'code'))
from src.offline.scientific_report import build_report
from src.offline.report_figures import build as build_figures
if __name__=='__main__':
 build_figures(ROOT)
 build_report({'root':ROOT,'out':ROOT/'results/monitor'})
 study=ROOT/'results/analysis/decision-review-20261218'
 out=ROOT/'results/analysis/report-revision-20261218';out.mkdir(parents=True,exist_ok=True)
 paths=[ROOT/'docs/technical_report.md',study/'CASES.md'];missing=[];count=0
 for p in paths:
  for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if target.startswith(('http:','https:','#')):continue
   count+=1
   if not (p.parent/urllib.parse.unquote(target.split('#')[0])).exists():missing.append(target)
 # report_provenance is written below, so its own link is allowed during first build.
 missing=[x for x in missing if not x.endswith(('results/analysis/report-revision-20261218/report_provenance.json','results/analysis/report-revision-20261218/verification.json'))]
 assert not missing,missing
 source=[Path(__file__).resolve(),ROOT/'scripts/verify_report_revision.py',ROOT/'code/src/offline/decision_study.py',ROOT/'code/src/offline/scientific_report.py',ROOT/'code/src/offline/report_revision.py',ROOT/'code/src/offline/report_figures.py',ROOT/'code/src/offline/receiver_baseline.py',ROOT/'scripts/build_report_figures.py',ROOT/'scripts/analyze_review_selection.py',ROOT/'results/analysis/decision-review-20261218/review_selection.json',ROOT/'results/analysis/defense-audit-20261218/requirements_current.csv',ROOT/'docs/judge_model.md',ROOT/'results/analysis/defense-audit-20261218/judge_identity.json']+sorted((ROOT/'docs/sections').glob('*.md'))
 data={'report_sha256':hashlib.sha256((ROOT/'docs/technical_report.md').read_bytes()).hexdigest(),'report_sources_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source},'raw_inputs_sha256':json.loads((study/'summary.json').read_text())['inputs_sha256'],'local_links_checked':count,'missing_links':missing,'new_inference_calls':0,'revision':'research framing, related work and descriptive review-selection analysis; original results unchanged','previous_report':'data/archives/report-baseline.md'}
 analysis=list((ROOT/'results/monitor/evaluation').glob('*.json*'))+[ROOT/'results/monitor/benchmark/labels.jsonl',ROOT/'results/monitor/benchmark/manifest.json',ROOT/'results/monitor/models/thresholds.json',ROOT/'results/monitor/archive/7b/episodes.json',ROOT/'results/monitor/archive/7b/distances.json',study/'summary.json',study/'outcomes.jsonl']
 data['frozen_analysis_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(analysis)}
 data['figure_manifest_sha256']=hashlib.sha256((ROOT/'results/analysis/report-figures-20261218/manifest.json').read_bytes()).hexdigest()
 (out/'report_provenance.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 print(ROOT/'docs/technical_report.md')
