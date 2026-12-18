"""Collect at the hard limit, analyze saved outputs and publish only this series."""
import concurrent.futures,datetime,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from qwen4b_orchestrate import OUT,HOSTS,collect,ssh
LIMIT=datetime.datetime.fromisoformat('2026-12-17T16:47:00+00:00').timestamp()
def cmd(args,timeout=90):
 r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
 if r.returncode:raise RuntimeError(' '.join(args[:3])+': '+r.stderr[-2000:])
 return r.stdout

def main():
 while time.time()<LIMIT:
  status=json.loads((OUT/'controller_status.json').read_text()) if (OUT/'controller_status.json').exists() else {}
  if status.get('phase')=='collected' or (OUT/'controller_error.json').exists():break
  time.sleep(20)
 # Error paths also preserve partial pilot and any already completed main calls.
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
  futures=[pool.submit(collect,h,phase) for h in HOSTS for phase in ['main','main_extra','pilot']]
  errors=[]
  for f in futures:
   try:f.result()
   except Exception as e:errors.append(str(e))
 if (OUT/'freeze.json').exists():
  result=cmd([sys.executable,str(ROOT/'scripts/qwen4b_analyze.py')],timeout=120)
  print(result,flush=True)
 else:
  (OUT/'REPORT.md').write_text('# Технический пилот Qwen3-4B\n\nОсновной тест не запускался: технический допуск не пройден или исчерпан бюджет.\nСм. controller_error.json и сохранённые nodes/*/pilot_status.json. Ошибка подготовки не является результатом проверки научной гипотезы.\n')
 (OUT/'finalization.json').write_text(json.dumps({'finished':datetime.datetime.now(datetime.timezone.utc).isoformat(),'collection_errors':errors,'analysis_python':sys.version,'no_new_calls_after_collection':True},ensure_ascii=False,indent=2))
 # Respect other work in this shared checkout: never switch branches or stage other paths.
 if cmd(['git','branch','--show-current']).strip()!='offline/v3.1':raise RuntimeError('Branch changed; results preserved without publishing')
 cmd(['git','add','--','experiments/qwen4b-20261217'])
 if cmd(['git','diff','--cached','--name-only','--','experiments/qwen4b-20261217']).strip():
  cmd(['git','commit','--only','-m','Record bounded Qwen3-4B experiment outputs','--','experiments/qwen4b-20261217'])
 cmd(['git','push','origin','offline/v3.1'],timeout=120)
 print('PUBLISHED '+cmd(['git','rev-parse','HEAD']).strip(),flush=True)
if __name__=='__main__':
 try:main()
 except Exception as e:
  (OUT/'finalization_error.json').write_text(json.dumps({'error':repr(e),'at':datetime.datetime.now(datetime.timezone.utc).isoformat()},ensure_ascii=False,indent=2));raise
