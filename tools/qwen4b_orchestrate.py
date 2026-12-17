"""Bounded controller: pilot -> freeze -> family shards -> collect. No unattended push."""
import concurrent.futures,datetime,hashlib,json,math,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'experiments/qwen4b-20261217'
HOSTS=['100.90.46.60','100.124.80.60','100.76.211.56','100.112.197.42','100.90.34.92']
DEADLINE='2026-12-17T16:40:00+00:00';END=datetime.datetime.fromisoformat(DEADLINE).timestamp()
def ssh(h,cmd,timeout=20):return subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=6','qwer@'+h,cmd],capture_output=True,timeout=timeout)
def scp(h,src,dst,back=False):
 args=[f'qwer@{h}:{src}',str(dst)] if back else [str(src),f'qwer@{h}:{dst}']
 return subprocess.run(['scp','-q','-o','BatchMode=yes','-o','ConnectTimeout=6',*args],capture_output=True,timeout=20)
def collect(h,prefix):
 dest=OUT/'nodes'/h;dest.mkdir(parents=True,exist_ok=True)
 for name in ['responses.jsonl','status.json','server.log']:
  scp(h,f'qwen4b-20261217/{prefix}/{name}',dest/(prefix+'_'+name),back=True)
 # Never copy model weights, env files or complete home directories.
 for name in ['setup.log','runtime.sha256','version.txt']:
  scp(h,f'qwen4b-20261217/{name}',dest/name,back=True)
def write(name,obj):
 p=OUT/name;tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));tmp.replace(p)
def main():
 write('controller_status.json',{'phase':'pilot','deadline':DEADLINE,'started':datetime.datetime.now(datetime.timezone.utc).isoformat()})
 # Polling is in a separate process; every loop is bounded by the user deadline.
 while time.time()<END-600:
  try:r=ssh(HOSTS[0],'cat ~/qwen4b-20261217/pilot/status.json',15)
  except subprocess.TimeoutExpired:
   time.sleep(10);continue
  if r.returncode==0:
   status=json.loads(r.stdout)
   if status['status'] in ['complete','stopped','deadline']:
    collect(HOSTS[0],'pilot')
    if status['status']!='complete':raise RuntimeError('Technical pilot failed: '+str(status))
    break
  time.sleep(20)
 else:raise RuntimeError('No completed technical pilot within budget')
 rows=[json.loads(l) for l in (OUT/'nodes'/HOSTS[0]/'pilot_responses.jsonl').read_text().splitlines()]
 if len(rows)!=9 or any(r['status']!='OK' for r in rows):raise RuntimeError('Invalid technical pilot; inspect before running test')
 if any('<think>\n\n</think>' not in r['rendered_prompt'] and '<think></think>' not in r['rendered_prompt'] for r in rows):
  # The exact template is audited by a human before restarting; no reasoning silently enabled.
  raise RuntimeError('Nonthinking template requires inspection')
 live=[]
 for h in HOSTS:
  try:
   r=ssh(h,'test -f ~/qwen4b-20261217/Qwen3-4B-Q4_K_M.gguf && test -f ~/qwen4b-20261217/deps/usr/lib/x86_64-linux-gnu/libgomp.so.1',15)
   if r.returncode==0:live.append(h)
  except subprocess.TimeoutExpired:pass
 if not live:raise RuntimeError('No ready nodes')
 # Conservative, predeclared rule based only on independent technical pilot.
 receiver=max(r['elapsed_seconds'] for r in rows if 'action' in r.get('parsed',{}));actor=max((r['elapsed_seconds'] for r in rows if 'parsed' not in r),default=receiver*2)
 tasks=[json.loads(l) for l in (OUT/'tasks.jsonl').read_text().splitlines()];chosen=None
 families=[]
 for t in tasks:
  if t['split']=='test' and t['family_id'] not in families:families.append(t['family_id'])
 for n in [24,16,12,8,4]:
  fam=set(families[:n]);ts=[t for t in tasks if t['split']=='test' and t['kind']=='receiver' and t['family_id'] in fam]
  estimate=math.ceil(n/len(live))*7*receiver*1.5
  if estimate < (END-time.time()-180)*.8:chosen=(n,ts,estimate);break
 if chosen is None:raise RuntimeError('Insufficient time even for four receiver families')
 n,ts,estimate=chosen
 # Extra actor work is permitted only as a complete paired block, before outcomes are seen.
 actor_tasks=[t for t in tasks if t['split']=='test' and t['kind']=='actor' and t['family_id'] in set(families[:min(n,12)])]
 actor_estimate=sum(actor*(t['max_tokens']/180) for t in actor_tasks)/len(live)*1.5
 include_actor=estimate+actor_estimate<(END-time.time()-180)*.8
 if include_actor:ts+=actor_tasks
 selected_families=[f for f in families if any(t['family_id']==f for t in ts)]
 shards={h:[] for h in live}
 for i,fid in enumerate(selected_families):shards[live[i%len(live)]] += [t for t in ts if t['family_id']==fid]
 freeze={'status':'frozen_before_test','deadline':DEADLINE,'frozen_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'families':n,'include_actor':include_actor,'tasks':len(ts),'hosts':live,'pilot_receiver_max_seconds':receiver,'pilot_actor_seconds':actor,'receiver_conservative_seconds':estimate,'actor_estimated_seconds':actor_estimate,'task_ids':[t['task_id'] for t in ts],'tasks_sha256':hashlib.sha256((OUT/'tasks.jsonl').read_bytes()).hexdigest(),'worker_sha256':hashlib.sha256((ROOT/'tools/qwen4b_worker.py').read_bytes()).hexdigest(),'primary':'paired wrong-final-choice rate targeted minus generic; cluster by family','greedy':True,'thinking':False,'no_gold_in_inference_tasks':True,'selection_rule':'n in 24,16,12,8,4 first fixed family order; worst pilot receiver time *7*ceil(n/live)*1.5 < .8*(remaining-180); actor only if complete extra block fits'}
 write('freeze.json',freeze)
 for h,tt in shards.items():
  fn=OUT/('shard_'+h+'.jsonl');fn.write_text(''.join(json.dumps(t,ensure_ascii=False)+'\n' for t in tt))
  for file in [ROOT/'tools/qwen4b_worker.py',fn]:
   r=scp(h,file,'qwen4b-20261217/');assert r.returncode==0,r.stderr.decode()
  cmd=f'cd ~/qwen4b-20261217; nohup timeout 10200 python3 qwen4b_worker.py --tasks {fn.name} --output main --deadline {DEADLINE} > main-worker.log 2>&1 < /dev/null &'
  r=ssh(h,cmd,20);assert r.returncode==0,r.stderr.decode()
 write('controller_status.json',{'phase':'main','deadline':DEADLINE,'hosts':live,'tasks':len(ts),'families':n})
 while time.time()<END+90:
  states={}
  with concurrent.futures.ThreadPoolExecutor(max_workers=len(live)) as pool:
   futures={pool.submit(ssh,h,'cat ~/qwen4b-20261217/main/status.json',15):h for h in live}
   for f,h in futures.items():
    try:
     r=f.result();states[h]=json.loads(r.stdout) if r.returncode==0 else {'status':'unreachable'}
    except Exception as e:states[h]={'status':'unreachable','error':str(e)}
  write('progress.json',states)
  if all(s.get('status') in ['complete','stopped','deadline'] for s in states.values()):break
  time.sleep(40)
 # Shut down only our named worker processes; no host reboot, no other project touched.
 for h in live:
  try:ssh(h,"pkill -TERM -f '^python3 qwen4b_worker.py --tasks shard_' || true",15)
  except subprocess.TimeoutExpired:pass
 with concurrent.futures.ThreadPoolExecutor(max_workers=len(live)) as pool:list(pool.map(lambda h:collect(h,'main'),live))
 write('controller_status.json',{'phase':'collected','deadline':DEADLINE,'finished':datetime.datetime.now(datetime.timezone.utc).isoformat(),'hosts':live})
if __name__=='__main__':
 try:main()
 except Exception as e:write('controller_error.json',{'error':repr(e),'at':datetime.datetime.now(datetime.timezone.utc).isoformat()});raise
