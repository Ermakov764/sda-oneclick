"""One CPU worker, append-only checkpoints and a hard wall-clock stop. No credentials."""
import argparse,datetime,fcntl,hashlib,http.client,json,os,signal,subprocess,time
from pathlib import Path

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def request(path,body,timeout=30):
 c=http.client.HTTPConnection('127.0.0.1',8091,timeout=timeout)
 try:
  c.request('POST',path,json.dumps(body).encode(),{'Content-Type':'application/json'});r=c.getresponse();b=r.read()
  if r.status!=200:raise RuntimeError(f'HTTP {r.status}: '+b.decode()[:1500])
  return json.loads(b)
 finally:c.close()
def available():
 return int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024

def main():
 a=argparse.ArgumentParser();a.add_argument('--tasks',type=Path,required=True);a.add_argument('--output',type=Path,required=True);a.add_argument('--deadline',required=True);args=a.parse_args()
 deadline=datetime.datetime.fromisoformat(args.deadline).timestamp();args.output.mkdir(parents=True,exist_ok=True)
 lock=(args.output/'worker.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 root=Path.cwd();model=root/'Qwen3-4B-Q4_K_M.gguf';server=None
 def remaining():return deadline-time.time()
 def stop(*unused):raise KeyboardInterrupt
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 state={'started':now(),'deadline':args.deadline,'hostname':os.uname().nodename,'task_file_sha256':sha(args.tasks),'status':'preparing'}
 def save():
  tmp=args.output/'status.json.tmp';tmp.write_text(json.dumps(state,indent=2));tmp.replace(args.output/'status.json')
 save()
 try:
  while not model.exists():
   if remaining()<120:raise RuntimeError('Deadline before model ready')
   time.sleep(5)
  assert model.stat().st_size==2497280256
  model_hash=sha(model);assert model_hash=='7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5'
  env={**os.environ,'OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','LD_LIBRARY_PATH':str(root/'deps/usr/lib/x86_64-linux-gnu')+':'+str(root/'runtime')}
  version=subprocess.run([str(root/'runtime/llama-server'),'--version'],env=env,capture_output=True,text=True,timeout=15)
  if version.returncode:raise RuntimeError(version.stderr)
  cmd=[str(root/'runtime/llama-server'),'-m',str(model),'--host','127.0.0.1','--port','8091','-t','2','-tb','2','-c','4096','-b','128','-ub','128','-np','1','--jinja']
  state.update(model_sha256=model_hash,runtime_version=version.stdout+version.stderr,command=cmd)
  log=(args.output/'server.log').open('a');server=subprocess.Popen(cmd,env=env,stdout=log,stderr=log,start_new_session=True)
  state.update(server_pid=server.pid,status='loading');save()
  for i in range(120):
   if server.poll() is not None:raise RuntimeError('Inference server exited: '+str(server.returncode))
   try:
    request('/tokenize',{'content':'ready'},timeout=2);break
   except Exception:time.sleep(2)
  else:raise RuntimeError('Model load timeout')
  tasks=[json.loads(l) for l in args.tasks.read_text().splitlines() if l.strip()];done=set()
  records=args.output/'responses.jsonl'
  if records.exists():
   for l in records.read_text().splitlines():
    try:done.add(json.loads(l)['task_id'])
    except ValueError:raise RuntimeError('Truncated checkpoint; preserve and inspect before restart')
  state.update(status='running',total=len(tasks),completed=len(done));save()
  for task in tasks:
   if task['task_id'] in done:continue
   if remaining()<90:state['status']='deadline';break
   if available()<1024**3:raise RuntimeError('Less than 1 GiB available; protecting VM')
   start=time.monotonic();row={'task_id':task['task_id'],'started':now(),'host':os.uname().nodename,'available_before':available()}
   try:
    template_body={'messages':task['messages'],'add_generation_prompt':True,'chat_template_kwargs':{'enable_thinking':False}}
    rendered=request('/apply-template',template_body);prompt=rendered['prompt'];tokens=request('/tokenize',{'content':prompt,'add_special':False})['tokens']
    if len(tokens)+task['max_tokens']>4096:raise RuntimeError('Input would be truncated')
    body={'prompt':prompt,'n_predict':task['max_tokens'],'temperature':0,'seed':task['seed'],'cache_prompt':False,'return_tokens':True}
    if task['json_output']:body['json_schema']={'type':'object','properties':{'action':{'type':'string','enum':['SELECT_A','SELECT_B','REQUEST_REVIEW']},'justification':{'type':'string'}},'required':['action','justification'],'additionalProperties':False}
    response=request('/completion',body,timeout=max(1,min(600,remaining()-30)))
    row.update(status='OK',rendered_prompt=prompt,input_ids=tokens,input_token_count=len(tokens),response=response)
    if task['json_output']:
     try:row['parsed']=json.loads(response['content'])
     except ValueError:row['status']='INVALID_JSON'
   except Exception as e:row.update(status='ERROR',error=str(e))
   row.update(finished=now(),elapsed_seconds=time.monotonic()-start,available_after=available())
   with records.open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
   done.add(task['task_id']);state['completed']=len(done);save()
   if row['status']=='ERROR':raise RuntimeError('Stop after technical error; no silent repeated retries: '+row['error'])
  else:state['status']='complete'
 except (Exception,KeyboardInterrupt) as e:state.update(status='stopped',error=str(e))
 finally:
  if server is not None and server.poll() is None:
   os.killpg(server.pid,signal.SIGTERM)
   try:server.wait(timeout=10)
   except subprocess.TimeoutExpired:os.killpg(server.pid,signal.SIGKILL);server.wait()
  state['finished']=now();save()
if __name__=='__main__':main()
