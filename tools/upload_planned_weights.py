#!/usr/bin/env python3
"""Transfer pinned full weights in Actions, or original partial blobs locally."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'model_weights/20261218/upload-plan.json'

def call(args):return subprocess.check_output(args,text=True,stderr=subprocess.PIPE)
def api(path):return json.loads(call(['gh','api',path]))
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  while b:=f.read(8*1024**2):h.update(b)
 return h.hexdigest()

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--mode',choices=['cloud','local','cloud-fragments'],required=True)
 ap.add_argument('--model')
 args=ap.parse_args()
 plan_path=PLAN.with_name('fragment-upload-plan.json') if args.mode=='cloud-fragments' else PLAN
 plan=json.loads(plan_path.read_text());repo=plan['repository'];tag=plan['release_tag']
 release=next(r for r in api(f'repos/{repo}/releases?per_page=100') if r['tag_name']==tag)
 assets_path=f'repos/{repo}/releases/{release["id"]}/assets?per_page=100'
 assets={a['name']:a for a in api(assets_path)}
 with tempfile.TemporaryDirectory(prefix='sda-weights-') as tmp:
  temp=Path(tmp);result=[]
  def upload(p,h):
   name=p.name;existing=assets.get(name)
   if existing and existing['size']==p.stat().st_size and existing.get('digest')=='sha256:'+h:
    print('Already verified:',name,flush=True);return existing
   for attempt in range(4):
    start=time.monotonic();print('Uploading:',name,p.stat().st_size,flush=True)
    try:
     call(['gh','release','upload',tag,str(p),'--repo',repo,'--clobber'])
     current={a['name']:a for a in api(assets_path)};a=current[name]
     if a.get('digest')!='sha256:'+h or a['size']!=p.stat().st_size:raise ValueError('Remote checksum mismatch: '+name)
     assets.update(current);print('GitHub SHA256 verified:',name,'seconds',round(time.monotonic()-start,1),flush=True);return a
    except (subprocess.CalledProcessError,ValueError):
     print('Retry:',attempt+1,name,flush=True)
     if attempt==3:raise
  selected=[f for f in plan['files'] if (f['incomplete']==(args.mode!='cloud')) and (not args.model or f['model']==args.model)]
  if not selected:raise ValueError('No matching model files')
  for item in selected:
   item=dict(item)
   if args.mode in ('cloud','cloud-fragments'):
    source=temp/'source.weights'
    print('Downloading pinned source:',item['path'],flush=True)
    command=['curl','-fLsS','--connect-timeout','20','--max-time','1200','--retry','4','--retry-all-errors','-o',str(source)]
    if args.mode=='cloud-fragments':command += ['--range','0-'+str(item['bytes']-1)]
    subprocess.run(command+[item['source_url']],check=True)
    if args.mode=='cloud-fragments' and source.stat().st_size>item['bytes']:
     with source.open('r+b') as f:f.truncate(item['bytes'])
   else:source=ROOT.parent/'.hf-cache/hub'/('models--Qwen--'+item['model'])/'blobs'/Path(item['path']).name
   if source.stat().st_size!=item['bytes'] or sha(source)!=item['sha256']:raise ValueError('Source file checksum mismatch: '+item['path'])
   parts=[];number=0
   with source.open('rb') as f:
    while data:=f.read(plan['part_size_bytes']):
     number+=1;h=hashlib.sha256(data).hexdigest()
     name=item['model']+'__'+Path(item['path']).name+f'.part{number:04d}'
     expected={'asset':name,'bytes':len(data),'sha256':h}
     if item['parts'] and expected!={k:item['parts'][number-1][k] for k in expected}:raise ValueError('Part differs from local plan: '+name)
     p=temp/name;p.write_bytes(data);del data
     asset=upload(p,h);parts.append(dict(expected,github_asset_id=asset['id']));p.unlink()
     progress={'mode':args.mode,'model':item['model'],'file':item['path'],'verified_parts_in_file':number,'last_asset':name,'completed_files':len(result)}
     (ROOT/'model_weights/20261218'/('progress-'+args.mode+'.json')).write_text(json.dumps(progress,indent=2)+'\n')
   item['parts']=parts;result.append(item)
   if args.mode in ('cloud','cloud-fragments'):source.unlink()
   print('File preserved:',item['path'],flush=True)
  name='cloud-result-'+args.model+'.json' if args.mode=='cloud' else ('cloud-fragments-result.json' if args.mode=='cloud-fragments' else 'local-result.json')
  output=ROOT/'model_weights/20261218'/name;output.write_text(json.dumps(result,indent=2)+'\n')
  upload(output,sha(output))
  print('TRANSFER FINISHED:',name,flush=True)

if __name__=='__main__':main()
