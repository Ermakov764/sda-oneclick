#!/usr/bin/env python3
"""Preserve cached weights as a resumable draft GitHub Release, without Git LFS.

Uses 512 MiB parts and checks each remote asset digest. Does not delete source
weights, does not execute model files, and never starts inference.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
STAGE=ROOT.parent/'.weight-release-20261218'
OUT=ROOT/'model_weights/20261218'
CACHE=ROOT.parent/'.hf-cache/hub'
REPO='Ermakov764/sda-oneclick'
TAG='model-weights-20261218'
PART=512*1024**2
MODELS={
 'Qwen2.5-0.5B-Instruct':('7ae557604adf67be50417f59c2c2f167def9a775','apache-2.0'),
 'Qwen2.5-7B-Instruct':('a09a35458c702b33eeacc393d103063234e8bc28','apache-2.0'),
 'Qwen2.5-3B-Instruct':('aa8e72537993ba99e69dfaafa59ed015b17504d1','qwen-research'),
 'Qwen3-4B-GGUF':('bc640142c66e1fdd12af0bd68f40445458f3869b','apache-2.0'),
}

def run(args):
    return subprocess.check_output(args,text=True,stderr=subprocess.PIPE)

def api(path):return json.loads(run(['gh','api',path]))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(8*1024**2):h.update(b)
    return h.hexdigest()

def main():
    STAGE.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True,parents=True)
    release=next((r for r in api(f'repos/{REPO}/releases?per_page=100') if r['tag_name']==TAG),None)
    if release is None:
        run(['gh','release','create',TAG,'--repo',REPO,'--draft','--target','offline/v3.1','--title','Preserved Qwen model weights — 2026-12-18','--notes','Upload in progress; manifests and restoration instructions will be attached before publication.'])
        release=next(r for r in api(f'repos/{REPO}/releases?per_page=100') if r['tag_name']==TAG)
    assets={a['name']:a for a in api(f'repos/{REPO}/releases/{release["id"]}/assets?per_page=100')}
    def upload(path,expected):
        name=path.name
        existing=assets.get(name)
        if existing and existing['size']==path.stat().st_size and existing.get('digest')=='sha256:'+expected:
            print('Already verified on GitHub:',name,flush=True)
            return existing
        for attempt in range(3):
            started=time.monotonic()
            print('Uploading:',name,path.stat().st_size,flush=True)
            try:
                run(['gh','release','upload',TAG,str(path),'--repo',REPO,'--clobber'])
                current={a['name']:a for a in api(f'repos/{REPO}/releases/{release["id"]}/assets?per_page=100')}
                asset=current[name]
                if asset['size']!=path.stat().st_size or asset.get('digest')!='sha256:'+expected:
                    raise ValueError('Remote checksum mismatch: '+name)
                assets.update(current)
                print('GitHub SHA256 verified:',name,'seconds',round(time.monotonic()-started,1),flush=True)
                return asset
            except (subprocess.CalledProcessError,ValueError) as e:
                print('Retry',attempt+1,name,type(e).__name__,flush=True)
                if attempt==2:raise
    metadata=STAGE/'metadata'
    for model,(revision,license_id) in MODELS.items():
        folder=metadata/model;folder.mkdir(parents=True,exist_ok=True)
        snapshot=CACHE/('models--Qwen--'+model)/'snapshots'/revision
        if snapshot.exists():
            for p in snapshot.iterdir():
                if p.is_file() and p.suffix!='.safetensors':shutil.copy2(p,folder/p.name)
        for name in ('LICENSE','README.md','NOTICE'):
            p=folder/name
            if p.exists():continue
            url=f'https://huggingface.co/Qwen/{model}/resolve/{revision}/{name}'
            print('Fetching source metadata:',model,name,flush=True)
            result=subprocess.run(['curl','-fLsS','--connect-timeout','10','--max-time','60','--retry','2','-o',str(p),url],capture_output=True,text=True)
            if result.returncode:
                p.unlink(missing_ok=True)
                if name!='NOTICE' or '404' not in result.stderr:
                    raise RuntimeError('Source metadata download failed: '+model+'/'+name)
        (folder/'PROVENANCE.json').write_text(json.dumps({'model':'Qwen/'+model,'revision':revision,'license':license_id,'incomplete_weights':model=='Qwen2.5-3B-Instruct'},indent=2)+'\n')
    archive=STAGE/'model-metadata.tar.gz'
    with tarfile.open(archive,'w:gz') as tf:
        for p in sorted(metadata.rglob('*')):
            if p.is_file():tf.add(p,arcname=str(p.relative_to(metadata)),recursive=False)
    manifest={'schema_version':1,'repository':REPO,'release_tag':TAG,'part_size_bytes':PART,'notes':['Unmodified weights; no new model inference.','Qwen2.5-3B entries are unfinished download fragments, not a complete or usable model.','Qwen3-4B Q4_K_M is re-fetched from the pinned original revision and matched to the experiment SHA256 because SSH source was unavailable.'],'models':{model:{'source':'https://huggingface.co/Qwen/'+model,'revision':rev,'license':lic,'complete':model!='Qwen2.5-3B-Instruct'} for model,(rev,lic) in MODELS.items()},'metadata':{'asset':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive)},'files':[]}
    source_files=[]
    # Full 0.5B and 7B, then partial 3B, then the exact experimental GGUF.
    for model in ('Qwen2.5-0.5B-Instruct','Qwen2.5-7B-Instruct'):
        snapshot=CACHE/('models--Qwen--'+model)/'snapshots'/MODELS[model][0]
        for p in sorted(snapshot.glob('*.safetensors')):
            source_files.append((model,p,p.name,False,None))
    model='Qwen2.5-3B-Instruct'
    for p in sorted((CACHE/('models--Qwen--'+model)/'blobs').glob('*.incomplete')):
        source_files.append((model,p,'incomplete-downloads/'+p.name,True,None))
    gguf=STAGE/'Qwen3-4B-Q4_K_M.gguf'
    # Check before publishing any part of the newly downloaded GGUF.
    expected='7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5'
    if gguf.is_file() and gguf.stat().st_size==2497280256 and sha(gguf)==expected:
        source_files.append(('Qwen3-4B-GGUF',gguf,gguf.name,False,expected))
    else:
        # Download can run concurrently with the earlier uploads; check again later.
        source_files.append(('Qwen3-4B-GGUF',gguf,gguf.name,False,expected))
    for model,p,name,incomplete,expected in source_files:
        if expected and (not p.is_file() or p.stat().st_size!=2497280256 or sha(p)!=expected):
            raise ValueError('Pinned GGUF not complete/verified yet; rerun after download finishes')
        item={'model':model,'path':model+'/'+name,'incomplete':incomplete,'bytes':p.stat().st_size,'parts':[]}
        file_hash=hashlib.sha256()
        with p.open('rb') as f:
            number=0
            while data:=f.read(PART):
                number+=1;file_hash.update(data)
                h=hashlib.sha256(data).hexdigest()
                asset_name=model+'__'+Path(name).name+f'.part{number:04d}'
                part=STAGE/asset_name
                part.write_bytes(data)
                del data
                asset=upload(part,h)
                item['parts'].append({'asset':asset_name,'bytes':part.stat().st_size,'sha256':h,'github_asset_id':asset['id']})
                part.unlink()
                (STAGE/'progress.json').write_text(json.dumps({'completed_files':len(manifest['files']),'current_file':item['path'],'verified_parts_in_current_file':number,'verified_remote_assets':len(assets),'last_verified_asset':asset_name},indent=2)+'\n')
        item['sha256']=file_hash.hexdigest()
        if expected and item['sha256']!=expected:raise ValueError('Unexpected GGUF digest')
        if p.suffix=='.safetensors' and len(p.resolve().name)==64 and item['sha256']!=p.resolve().name:
            raise ValueError('Cache blob SHA256 mismatch')
        manifest['files'].append(item)
        (STAGE/'partial-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        print('Completed file:',item['path'],item['sha256'],flush=True)
    upload(archive,manifest['metadata']['sha256'])
    dest=OUT/'weights-manifest.json';dest.write_text(json.dumps(manifest,indent=2)+'\n')
    # Metadata assets contain original model cards, configs, tokenizers and licenses.
    shutil.copy2(archive,OUT/archive.name)
    upload(dest,sha(dest))
    restore=ROOT/'tools/restore_model_weights.py'
    upload(restore,sha(restore))
    sums=OUT/'SHA256SUMS'
    lines=[f'{p["sha256"]}  {p["asset"]}' for f in manifest['files'] for p in f['parts']]
    lines += [f'{sha(p)}  {p.name}' for p in (dest,archive,restore)]
    sums.write_text('\n'.join(lines)+'\n');upload(sums,sha(sums))
    verification={'release_id':release['id'],'tag':TAG,'files':len(manifest['files']),'weight_bytes':sum(f['bytes'] for f in manifest['files']),'weight_parts':sum(len(f['parts']) for f in manifest['files']),'all_remote_asset_sha256_verified':True,'url':f'https://github.com/{REPO}/releases/tag/{TAG}'}
    (OUT/'verification.json').write_text(json.dumps(verification,indent=2)+'\n')
    print('UPLOAD COMPLETE — DRAFT READY:',json.dumps(verification),flush=True)

if __name__=='__main__':main()
