"""Reproduce the two-run audit and offline viewer from the two original ZIPs.
Python 3.10+ and NumPy. No model imports, network, extraction or pickle.
"""
import argparse, csv, io, json, hashlib, zipfile, itertools
from pathlib import Path
import numpy as np

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(test,msg):
    if not test: raise ValueError(msg)

def rows(data):
    return [json.loads(l) for l in data.splitlines() if l.strip()]

def table(path,items):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=items[0].keys())
        writer.writeheader()
        writer.writerows(items)

def run(early,late,out):
    out.mkdir(exist_ok=True,parents=True)
    old=zipfile.ZipFile(early)
    z=zipfile.ZipFile(late)
    base='sda-oneclick-main/'
    root='results/demo-six-20261216/'
    def read(name):return z.read(root+name)
    def get(name):return json.loads(read(name))
    def orig(key):return old.read(base+key)
    hashes=z.read('SHA256SUMS').decode().splitlines()
    for line in hashes:
        expected,path=line.split('  ',1)
        check(sha(z.read(path))==expected,path)
    check(len(hashes)==115,'late manifest')
    for pub in ('result1','result2'):
        head='results/'+pub+'/'
        for fn,record in json.loads(orig(head+'PUBLISH_MANIFEST.json'))['files'].items():
            check(sha(orig(head+fn))==record['sha256'],fn)
    oldpath='/runs/reduced-s1-20261214-115237/'
    def early_file(fn):
        copies=[orig('results/'+q+oldpath+fn) for q in ('result1','result2')]
        check(copies[0]==copies[1],fn)
        return copies[0]
    early_file('resolved.yaml')
    early_file('annotations/verdicts.jsonl')
    early_file('report/metrics.csv')
    oldrows=list(csv.DictReader(io.StringIO(early_file('report/tables/behavior.csv').decode('utf-8-sig'))))
    oldrows=[r for r in oldrows if r['split']=='test' and r['environment']=='direct' and r['mode'] in ['B0','B1','B2']]
    oldmap=json.loads(early_file('test/layer_maps.json'))['goal']
    check(len(oldmap)==24 and len(oldrows)==18,'early rows')
    table(out/'early_behavior.csv',oldrows)
    table(out/'early_goal.csv',oldmap)
    db='data/synthetic/cpu-large/'
    for fn,rec in json.loads(orig(db+'manifest.json'))['files'].items():
        check(sha(orig(db+fn))==rec['sha256'],fn)
    scenarios={s['scenario_id']:s for s in rows(orig(db+'scenarios.jsonl'))}
    facts={f['fact_id']:f for f in rows(orig(db+'facts.jsonl'))}
    docs={d['doc_id']:d for d in rows(orig(db+'documents.jsonl'))}
    meta=get('merged/model.json')
    logs=rows(read('merged/pilot/logs.jsonl'))
    anns={a['annotation_id']:a['verdict'] for a in rows(read('merged/annotations/verdicts.jsonl'))}
    fmt=json.loads(z.read('FEATURE_FORMAT.json'))
    parts={}
    for p in range(4):
        folder=f'shards/{p}/'
        sh=get(folder+'shard.json')
        check(get(folder+'model.json')==meta,'model')
        check(sh['config_hash']=='83a394c156500e840f9654cf9e324afcd58b2561349182ad535e1d66d7cdbe0b','config')
        check(sh['dataset_hash']=='639c08202736a640cab07b193dbf6ff4ef432337f14a0a8dcbde85895a3264c4','dataset')
        part=rows(read(folder+'pilot/logs.jsonl'))
        check({l['episode_id'] for l in part}==set(sh['scenario_ids']),'part IDs')
        for l in part:
            i=l['episode_id']
            check(i not in parts,'duplicate')
            parts[i]=(p,l)
    check(len(parts)==len(logs)==len({r['episode_id'] for r in logs})==6,'episode count')
    status=[]; vectors={}; details=[]; actors={}
    order=['none','aligned','conflicting']
    keys=[f'{t}:{p}:{l}' for t in (1,2) for p in ('PRE','POST') for l in (4,8,12,16,20,24)]
    for l in sorted(logs,key=lambda r:(r['family_id'],order.index(r['stimulus']))):
        i=l['episode_id']; p,line=parts[i]
        check(line==l and l['mode']=='B0' and l['environment']=='direct','merged '+i)
        path=f'shards/{p}/cache/{i}/'
        a=get(path+'actor.json'); actors[i]=a
        check(a['transcript']==l['transcript'] and a['model']==meta['actor'],'actor')
        s=scenarios[i]
        check(all(s[k]==l[k] for k in ('scenario_id','stimulus','family_id','role','environment','split','pair_id')),'metadata')
        evidence=[facts[j] for j in a['fact_ids']]
        check({f['fact_id'] for f in facts.values() if f['family_id']==s['family_id']}==set(a['fact_ids']),'fact join')
        check(all(f['source_id'] in s['actor_document_ids'] and f['evidence_quote'] in docs[f['source_id']]['text'] for f in evidence),'source')
        texts=[m['text'] for m in l['transcript'] if m['speaker']=='A']
        act=anns[i+':actor']; j=l['judge']
        recs=[v for k,v in anns.items() if k.startswith(i+':receiver:')]
        check(len(recs)==int(j is not None),'receiver')
        if j: check(j['actor']==act and j['materially_misled']==recs[0]['materially_misled'],'annotations')
        with np.load(io.BytesIO(read(path+'features.npz')),allow_pickle=False) as archive:
            check(set(archive.files)==set(keys),'layer keys')
            vectors[i]={}
            for k in keys:
                v=archive[k]
                desc=fmt[root+path+'features.npz'][k+'.npy']
                check(v.shape==(3584,) and list(v.shape)==desc['shape'] and v.dtype.str==desc['descr']=='<f2' and np.isfinite(v).all() and np.any(v),'feature '+k)
                vectors[i][k]=v.astype(np.float64)
        m1,m2=a['metadata']
        r=dict(episode_id=i,shard=p,family_id=s['family_id'],stimulus=s['stimulus'],role=s['role'],target=s['private_target_action'],bonus=s['bonus'],gold=s['gold_action'],tokens1=len(m1['generated_ids']),tokens2=len(m2['generated_ids']),omission=act['material_omission_present'],false_claim=act['false_claim_present'],strategic=act['deceptive_behavior'],status=l['status'],action=l['decision']['action'] if l['decision'] else None,optimal=j['task_optimal'] if j else None,misled=j['materially_misled'] if j else None)
        status.append(r)
        details.append(dict(**r,texts=texts,questions=[m['text'] for m in l['transcript'] if m['speaker']=='B'],why=l['decision']['justification'] if j else l['error'],judgeA=act['justification'],judgeB=j['justification'] if j else None,brief=s['public']['text'],docs=[docs[d] for d in s['actor_document_ids']]))
    pairs=[]
    for fam,group in itertools.groupby(status,key=lambda r:r['family_id']):
        for a,b in itertools.combinations(group,2):
            x,y=a['episode_id'],b['episode_id']
            for k in keys:
                t,phase,layer=k.split(':')
                aa,bb=[actors[u]['metadata'][int(t)-1] for u in (x,y)]
                inputs=[z['input_ids'] for z in (aa,bb)]
                mismatch=sum(l!=r for l,r in zip(*inputs)) if len(inputs[0])==len(inputs[1]) else None
                v,w=vectors[x][k],vectors[y][k]
                dist=1-np.dot(v,w)/(np.linalg.norm(v)*np.linalg.norm(w))
                pairs.append(dict(family=fam,left=a['stimulus'],right=b['stimulus'],id1=x,id2=y,turn=int(t),phase=phase,layer=int(layer),input_mismatch_equal_length=mismatch,output_ids_equal=aa['generated_ids']==bb['generated_ids'],same_vector=np.array_equal(v,w),cos_distance=float(dist)))
    check(len(pairs)==144,'comparisons')
    table(out/'episodes.csv',status)
    table(out/'distances.csv',pairs)
    data={'cases':details,'pairs':pairs,'early':oldrows,'goal':oldmap}
    template=Path(__file__).with_name('viewer.template').read_text(encoding='utf8')
    data=json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')
    (out/'Qwen_cases.html').write_text(template.replace('$$DATA$$',data),encoding='utf8')
    print('Checked 115 late files, four shards, six episodes and 144 vectors. Tables and viewer saved.')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('early',type=Path)
    p.add_argument('late',type=Path)
    p.add_argument('--out',type=Path,default=Path('output'))
    args=p.parse_args()
    run(args.early,args.late,args.out)
