#!/usr/bin/env python3
"""Verify every remote part, assemble a complete manifest, upload recovery metadata.

Leaves the release as a draft. Publish only after committing and pushing the
verified manifest and documentation.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'model_weights/20261218'

def call(args):
 for attempt in range(4):
  try:return subprocess.check_output(args,text=True,stderr=subprocess.PIPE)
  except subprocess.CalledProcessError:
   if attempt==3:raise
   time.sleep(3)

def api(path):return json.loads(call(['gh','api',path]))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 plan=json.loads((OUT/'upload-plan.json').read_text());repo=plan['repository'];tag=plan['release_tag']
 release=next(r for r in api(f'repos/{repo}/releases?per_page=100') if r['tag_name']==tag)
 assets_url=f'repos/{repo}/releases/{release["id"]}/assets?per_page=100'
 assets={a['name']:a for a in api(assets_url)}
 actual={}
 with tempfile.TemporaryDirectory() as temp:
  for name in ['cloud-result-'+m+'.json' for m in plan['models'] if plan['models'][m]['complete']]+(['cloud-fragments-result.json'] if 'cloud-fragments-result.json' in assets else ['local-result.json']):
   call(['gh','release','download',tag,'--repo',repo,'--pattern',name,'--dir',temp,'--clobber'])
   p=Path(temp)/name
   if assets[name].get('digest')!='sha256:'+sha(p):raise ValueError('Result manifest checksum mismatch: '+name)
   for item in json.loads(p.read_text()):
    if item['path'] in actual:raise ValueError('Duplicate source file')
    actual[item['path']]=item
 expected={f['path']:f for f in plan['files']}
 if set(actual)!=set(expected):raise ValueError('Incomplete file set')
 part_count=0;total_bytes=0
 files=[]
 for path,item in expected.items():
  saved=actual[path]
  for field in ('model','path','incomplete','bytes','sha256'):
   if saved[field]!=item[field]:raise ValueError('Source mismatch: '+path+'/'+field)
  if item['parts'] and [{k:p[k] for k in ('asset','bytes','sha256')} for p in saved['parts']]!=item['parts']:
   raise ValueError('Local part checksums differ: '+path)
  if sum(p['bytes'] for p in saved['parts'])!=item['bytes']:raise ValueError('Wrong total length: '+path)
  for n,part in enumerate(saved['parts'],1):
   name=item['model']+'__'+Path(path).name+f'.part{n:04d}'
   if part['asset']!=name or not 0<part['bytes']<=plan['part_size_bytes']:raise ValueError('Wrong part layout')
   a=assets[name]
   if a['state']!='uploaded' or a['size']!=part['bytes'] or a.get('digest')!='sha256:'+part['sha256']:
    raise ValueError('Remote verification failed: '+name)
   part_count+=1
  total_bytes+=item['bytes'];files.append(saved)
 manifest=dict(plan,files=files)
 dest=OUT/'weights-manifest.json';dest.write_text(json.dumps(manifest,indent=2)+'\n')
 metadata=OUT/'model-metadata.tar.gz'
 if sha(metadata)!=plan['metadata']['sha256']:raise ValueError('Local metadata changed')
 def upload(p):
  h=sha(p)
  call(['gh','release','upload',tag,str(p),'--repo',repo,'--clobber'])
  a=next(a for a in api(assets_url) if a['name']==p.name)
  if a['size']!=p.stat().st_size or a.get('digest')!='sha256:'+h:raise ValueError('Metadata remote verification failed: '+p.name)
  return a
 readme=OUT/'README.md'
 text=readme.read_text()
 text=text.replace('До окончания загрузки релиз остаётся черновиком. Статус успешного завершения фиксируется в `verification.json` вместе с итоговым манифестом.',f'Загрузка завершена: {part_count} частей, {total_bytes:,} байт исходных весов и незавершённых фрагментов. Все части проверены по SHA-256 GitHub; результат проверки — в `verification.json`.')
 text=text.replace('Qwen2.5-7B и 0.5B копируются из локального кэша без изменения байтов.', 'Qwen2.5-7B и 0.5B сохранены через GitHub Actions из закреплённых версий источника. Полные SHA-256 файлов и каждой части совпадают с рассчитанными по исходному локальному кэшу; байты не изменены.')
 readme.write_text(text)
 restore=ROOT/'tools/restore_model_weights.py'
 sums=OUT/'SHA256SUMS'
 lines=[f'{p["sha256"]}  {p["asset"]}' for f in files for p in f['parts']]
 lines += [f'{sha(p)}  {p.name}' for p in (dest,metadata,restore,readme)]
 sums.write_text('\n'.join(lines)+'\n')
 for p in (dest,metadata,restore,readme,sums):upload(p)
 verification={'release_id':release['id'],'tag':tag,'source_files':len(files),'weight_bytes':total_bytes,'weight_parts':part_count,'all_remote_part_sha256_verified':True,'actions_runs':['https://github.com/'+repo+'/actions/runs/50322926223','https://github.com/'+repo+'/actions/runs/50323436141'],'all_recovery_metadata_sha256_verified':True,'full_models':['Qwen2.5-0.5B-Instruct','Qwen2.5-7B-Instruct','Qwen3-4B-GGUF'],'incomplete_fragments_model':'Qwen2.5-3B-Instruct','url':f'https://github.com/{repo}/releases/tag/{tag}'}
 proof=OUT/'verification.json';proof.write_text(json.dumps(verification,indent=2)+'\n');upload(proof)
 print(json.dumps(verification,indent=2))

if __name__=='__main__':main()
