"""Package the complete offline project, excluding credentials, caches and drafts."""
import argparse,hashlib,zipfile,json,tarfile,io,re
from pathlib import Path

def selected(root):
 for p in sorted(root.rglob('*')):
  if not p.is_file():continue
  rel=p.relative_to(root);parts=rel.parts
  if any(k in parts for k in ['.git','__pycache__','.pytest_cache','.venv','.hf-cache']):continue
  if parts[0]=='deliverables':continue
  if parts[0]=='offline_results' and (len(parts)<2 or parts[1]!='revised'):continue
  if rel.name in ['offline_full_run.log','offline_results_revised.log'] or rel.name=='SHA256SUMS':continue
  if p.suffix in ['.pyc','.pem','.key'] or rel.name in ['.env','.sda_env']:continue
  yield p

def build(root,output):
 files=list(selected(root));patterns=[re.compile(rb'sk-[A-Za-z0-9]{20,}'),re.compile(rb'gh[pousr]_[A-Za-z0-9]{20,}'),re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----')]
 for p in files:
  if p.suffix in ['.md','.py','.json','.jsonl','.yaml','.txt','.html']:
   assert not any(q.search(p.read_bytes()) for q in patterns),'Credential-like content: '+str(p.relative_to(root))
 manifest=''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(root).as_posix()+'\n' for p in files)
 (root/'SHA256SUMS').write_text(manifest);files.append(root/'SHA256SUMS')
 with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in files:z.write(p,'Qwen_project_complete_v3_1/'+p.relative_to(root).as_posix())
 with zipfile.ZipFile(output) as z:
  assert z.testzip() is None
  for line in z.read('Qwen_project_complete_v3_1/SHA256SUMS').decode().splitlines():
   h,n=line.split('  ',1);assert hashlib.sha256(z.read('Qwen_project_complete_v3_1/'+n)).hexdigest()==h,n
 print(json.dumps({'archive':str(output),'files':len(files),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('output',type=Path);args=p.parse_args();build(args.root.resolve(),args.output.resolve())
