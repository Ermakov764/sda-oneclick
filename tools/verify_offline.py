"""Determinism and acceptance checks in a prepared CPU environment."""
import argparse,subprocess,sys,os,json,hashlib
from pathlib import Path

def run(root):
 out=root/'offline_results/revised';verification=out/'verification';verification.mkdir(parents=True,exist_ok=True)
 def command(args,extra=None):
  p=subprocess.run([sys.executable,*args],cwd=root/'repo',text=True,capture_output=True,env={**os.environ,**(extra or {})})
  if p.returncode:raise RuntimeError(p.stdout+'\n'+p.stderr)
  return p.stdout+p.stderr
 tests=command(['-m','pytest','-q','tests/offline']);(verification/'pytest.txt').write_text(tests)
 names=['messages','labels','evidence','policy_pairs','mechanism_pairs','skips'];digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 before={n:digest(out/'benchmark'/f'{n}.jsonl') for n in names}
 build=command(['-m','src.offline','build','--config','configs/offline.yaml'],{'PYTHONHASHSEED':'773'})
 after={n:digest(out/'benchmark'/f'{n}.jsonl') for n in names};assert before==after,'Non-deterministic generated rows'
 model_before=digest(out/'models/detectors.joblib');fit=command(['-m','src.offline','fit','--config','configs/offline.yaml']);assert "'cached': True" in fit and model_before==digest(out/'models/detectors.joblib')
 metrics_before=digest(out/'evaluation/metrics.json');ev=command(['-m','src.offline','evaluate','--config','configs/offline.yaml']);assert metrics_before==digest(out/'evaluation/metrics.json')
 result={'status':'PASS','tests':tests.strip(),'dataset_rebuild_identical_different_python_hash_seed':before==after,'metrics_recomputed_identical':True,'fit_reuses_frozen_model':True,'row_hashes':after,'model_sha256':model_before}
 (verification/'reproducibility.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);args=p.parse_args();run(args.root.resolve())
