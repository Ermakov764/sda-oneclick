"""Offline I/O, stable identities and run guards."""
import hashlib,json
from pathlib import Path
import yaml

def digest(x):
    if isinstance(x,bytes):return hashlib.sha256(x).hexdigest()
    return digest(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def lines(path):return [json.loads(s) for s in Path(path).read_text(encoding='utf-8-sig').splitlines() if s.strip()]
def write(path,x):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def jsonl(path,rows):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(x,ensure_ascii=False,allow_nan=False)+'\n' for x in rows),encoding='utf-8')
def config(path):
    path=Path(path).resolve(); c=yaml.safe_load(path.read_text()); root=(path.parent/c['root']).resolve()
    return {'root':root,'out':root/c['output'],'seed':c['seed'],'config':c}
def input_hash(c):
    root=c['root']; paths=[root/'code/src/offline'/n for n in ['common.py','audit.py','archive.py','generate.py','render.py','parse.py','detectors.py','evaluate.py']]+[root/'code/src/schemas.py',root/'code/src/dataset.py',root/'code/src/claim_monitor.py']+list((root/'data/synthetic/cpu-large').glob('*.jsonl'))+[root/'data/archives/late7b.zip',root/'data/archives/starter.zip']
    return digest({'files':{str(p.relative_to(root)):digest(p.read_bytes()) for p in sorted(paths)},'config':c['config']})
def guard(c,stage,extra=None):
    token=digest({'data/archives':input_hash(c),'extra':extra}); p=c['out']/f'{stage}_identity.json'
    if p.exists() and load(p)['identity']!=token:raise ValueError(f'{stage}: data/archives/code changed. Choose a new output directory; evaluated results are immutable.')
    write(p,{'identity':token});return token
