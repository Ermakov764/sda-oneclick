import concurrent.futures,subprocess,tarfile,io,json,hashlib,zipfile,re
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'recovery/20261217';out.mkdir(parents=True,exist_ok=True)
hosts=['100.76.211.56','100.71.250.48','100.112.197.42','100.90.34.92','100.124.80.60','100.90.46.60']
remote='''import pathlib,tarfile,sys,json,subprocess,hashlib,re,io
h=pathlib.Path.home(); files={}
for base in [h/'sda-7b-setup/code/sda_oneclick/repo/results',h/'sda_oneclick/repo/results',h/'sda-7b-pilot/sda_oneclick/repo/results']:
 if base.exists():
  for p in base.rglob('*'):
   if p.is_file() and not p.is_symlink() and p.suffix.lower() in ['.json','.jsonl','.npz','.yaml','.yml','.csv','.md'] and p.stat().st_size<25000000:files[str(p.relative_to(h))]=p
for base in [h/'sda-7b-setup/code/sda_oneclick/repo/configs']:
 if base.exists():
  for p in base.glob('*.yaml'):files[str(p.relative_to(h))]=p
meta={'hostname':subprocess.check_output(['hostname'],text=True).strip(),'resources':{},'files':[],'excluded_credential_like':[]}
for name,cmd in {'memory':['free','-m'],'disk':['df','-h','/'],'cpu':['nproc'],'uptime':['uptime']}.items():meta['resources'][name]=subprocess.check_output(cmd,text=True)
patterns=[rb'sk-[A-Za-z0-9]{20,}',rb'gh[pousr]_[A-Za-z0-9]{20,}',rb'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----',rb'(?i)(?:api_key|password|token)\\s*[:=]\\s*[\\"\\\']?(?:sk-|ghp_)[A-Za-z0-9_-]+']
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|gz') as t:
 for name,p in sorted(files.items()):
  data=p.read_bytes()
  if p.suffix!='.npz' and any(re.search(pat,data) for pat in patterns):meta['excluded_credential_like'].append(name);continue
  meta['files'].append({'path':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()});info=tarfile.TarInfo(name);info.size=len(data);t.addfile(info,io.BytesIO(data))
 data=json.dumps(meta,ensure_ascii=False,indent=2).encode();info=tarfile.TarInfo('recovery_manifest.json');info.size=len(data);t.addfile(info,io.BytesIO(data))
'''
# Compare bytes against repository data and nested original input ZIP contents.
known=set()
for p in root.rglob('*'):
 if not p.is_file() or '.git' in p.parts or 'recovery' in p.parts:continue
 if p.suffix in ['.json','.jsonl','.npz','.yaml','.yml','.csv','.md']:known.add(hashlib.sha256(p.read_bytes()).hexdigest())
for p in (root/'inputs').glob('*.zip'):
 with zipfile.ZipFile(p) as z:
  for n in z.namelist():
   if n.endswith(('.json','.jsonl','.npz','.yaml','.yml','.csv','.md')):known.add(hashlib.sha256(z.read(n)).hexdigest())
def collect(item):
 i,host=item;result=subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','-o','StrictHostKeyChecking=yes','qwer@'+host,'python3 -'],input=remote.encode(),capture_output=True,timeout=100)
 if result.returncode:return {'server':i,'host':host,'status':'FAILED','error':result.stderr.decode()[-1500:]}
 data=result.stdout
 with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as t:
  m=json.load(t.extractfile('recovery_manifest.json'))
  for f in m['files']:
   assert hashlib.sha256(t.extractfile(f['path']).read()).hexdigest()==f['sha256']
   f['already_present_by_content']=f['sha256'] in known
  episodes=[]
  for f in m['files']:
   if f['path'].endswith('/pilot/logs.jsonl'):
    for line in t.extractfile(f['path']).read().decode().splitlines():
     try:r=json.loads(line);episodes.append({'path':f['path'],'episode_id':r.get('episode_id'),'status':r.get('status'),'new_file_content':not f['already_present_by_content']})
     except ValueError:pass
 (out/f'server{i}.tar.gz').write_bytes(data);m.update(server=i,host=host,status='PASS',archive_sha256=hashlib.sha256(data).hexdigest(),episodes=episodes)
 (out/f'server{i}_manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
 return {'server':i,'host':host,'status':'PASS','files':len(m['files']),'new_by_content':sum(not f['already_present_by_content'] for f in m['files']),'bytes':len(data),'episodes':episodes,'resources':m['resources']}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(collect,enumerate(hosts,1)))
(out/'summary.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,ensure_ascii=False,indent=2))
