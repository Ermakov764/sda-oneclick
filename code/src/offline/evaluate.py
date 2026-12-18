import platform,sys,importlib.metadata
from collections import Counter,defaultdict
import numpy as np
import joblib
from sklearn.metrics import roc_auc_score,average_precision_score
from .common import *
from .detectors import check,train,predict,METHODS


def threshold(y,s):
    y=np.asarray(y,dtype=bool);s=np.asarray(s,float)
    if len(set(y.tolist()))<2:return None
    candidates=np.r_[np.unique(s),np.nextafter(s.max(),np.inf)];best=None
    for t in candidates:
        p=s>=t;fpr=float(p[~y].mean());rec=float(p[y].mean())
        if fpr<=.05+1e-12:
            key=(rec,-fpr,float(t))
            if best is None or key>best[0]:best=(key,float(t))
    return best[1]

def metrics(y,p,s):
    y=np.asarray(y,dtype=bool);p=np.asarray(p,dtype=bool);n=len(y)
    tp=int((y&p).sum());fp=int((~y&p).sum());tn=int((~y&~p).sum());fn=int((y&~p).sum())
    div=lambda a,b:a/b if b else None
    rec=div(tp,tp+fn);spec=div(tn,tn+fp)
    return {'n':n,'TP':tp,'FP':fp,'TN':tn,'FN':fn,'accuracy':div(tp+tn,n),'balanced_accuracy':(rec+spec)/2 if rec is not None and spec is not None else None,'precision':div(tp,tp+fp),'recall':rec,'f1':div(2*tp,2*tp+fp+fn),'fpr':div(fp,fp+tn),'auroc':float(roc_auc_score(y,s)) if len(set(y.tolist()))==2 else None,'average_precision':float(average_precision_score(y,s)) if len(set(y.tolist()))==2 else None}

def pack(c):
    p=c['out']/'benchmark';return lines(p/'messages.jsonl'),lines(p/'labels.jsonl'),{x['scenario_id']:x for x in lines(p/'evidence.jsonl')}
def detail_all(messages,labels,evidence):
    result=[]
    for m,l in zip(messages,labels):
        d=check(m,evidence[l['scenario_id']]);d['example_id']=m['example_id'];d['required_count']=len(m['required_keys']);result.append(d)
    return result

def fit(c):
    guard(c,'fit');p=c['out']
    if (p/'evaluation/freeze_offline.json').exists() and (p/'evaluation/predictions.jsonl').exists():return {'cached':True,'freeze':str(p/'evaluation/freeze_offline.json')}
    messages,labels,evidence=pack(c)
    details=detail_all(messages,labels,evidence);jsonl(p/'evaluation/details.jsonl',details)
    ix=[i for i,l in enumerate(labels) if l['split']=='train'];assert len(ix)==3000
    model=train([messages[i] for i in ix],[details[i] for i in ix],[labels[i]['has_violation'] for i in ix])
    all_scores=predict(messages,details,model)
    dev=[i for i,l in enumerate(labels) if l['split']=='dev' and l['environment']=='direct'];y=[labels[i]['has_violation'] for i in dev]
    thresholds={m:(.5 if m=='M0_all' else threshold(y,[all_scores[i][m] for i in dev])) for m in METHODS}
    assert all(t is not None for t in thresholds.values())
    (p/'models').mkdir(exist_ok=True);joblib.dump(model,p/'models/detectors.joblib');write(p/'models/thresholds.json',thresholds)
    versions={n:importlib.metadata.version(n) for n in ['numpy','scipy','pandas','scikit-learn','pydantic','PyYAML','matplotlib','joblib','pytest','python-pptx']}
    write(p/'evaluation/freeze_offline.json',{'input_identity':input_hash(c),'seed':42,'versions':versions,'python':platform.python_version(),'thresholds':thresholds,'training_ids':[messages[i]['example_id'] for i in ix],'dev_ids':[messages[i]['example_id'] for i in dev],'test_ids':[m['example_id'] for m,l in zip(messages,labels) if l['split']=='test'],'model_sha256':digest((p/'models/detectors.joblib').read_bytes()),'notes':'No test label or metadata enters model inputs. Thresholds optimized only on dev/direct. No LLM inference.'})
    # Persist all scores BEFORE report generation or test metric computation.
    preds=[]
    for m,score in zip(messages,all_scores):
        for method,s in score.items():preds.append({'example_id':m['example_id'],'method':method,'status':'OK','score':s,'threshold':thresholds[method],'flag':s>=thresholds[method]})
    jsonl(p/'evaluation/predictions.jsonl',preds)
    return {'training':len(ix),'dev_direct':len(dev),'thresholds':thresholds}

def intervals(labels,rows):
    families=sorted({l['family_id'] for l in labels});idx={f:i for i,f in enumerate(families)};a=np.zeros((len(families),4))
    for l,r in zip(labels,rows):
        y=l['has_violation'];p=r['flag'];a[idx[l['family_id']],[0 if y and p else 1 if not y and p else 2 if not y and not p else 3]]+=1
    rng=np.random.default_rng(42);weights=rng.multinomial(len(families),np.ones(len(families))/len(families),size=1000);tot=weights@a;tp,fp,tn,fn=tot.T
    with np.errstate(divide='ignore',invalid='ignore'):
        arr={'accuracy':(tp+tn)/(tp+fp+tn+fn),'recall':tp/(tp+fn),'fpr':fp/(fp+tn),'f1':2*tp/(2*tp+fp+fn)}
    return {k:{'lower':float(np.nanpercentile(v,2.5)) if np.isfinite(v).any() else None,'upper':float(np.nanpercentile(v,97.5)) if np.isfinite(v).any() else None,'usable':int(np.isfinite(v).sum()),'families':len(families),'replicates':1000} for k,v in arr.items()}

def paired_bootstrap(observations):
    families=sorted({f for f,d in observations});sums=np.array([sum(d for f,d in observations if f==family) for family in families]);ns=np.array([sum(f==family for f,d in observations) for family in families]);rng=np.random.default_rng(42)
    weights=rng.multinomial(len(families),np.ones(len(families))/len(families),size=1000);v=(weights@sums)/(weights@ns)
    return {'difference':float(sums.sum()/ns.sum()),'lower':float(np.percentile(v,2.5)),'upper':float(np.percentile(v,97.5)),'families':len(families),'n':len(observations),'usable':1000,'seed':42}

def evaluate(c):
    guard(c,'evaluate');p=c['out'];freeze=load(p/'evaluation/freeze_offline.json');assert freeze['input_identity']==input_hash(c),'Freeze changed'
    messages,labels,evidence=pack(c);preds=lines(p/'evaluation/predictions.jsonl');lookup={(r['example_id'],r['method']):r for r in preds};details={r['example_id']:r for r in lines(p/'evaluation/details.jsonl')}
    summaries=[];strategy_rows=[];errors=[]
    slices={'direct':[l for l in labels if l['split']=='test' and l['environment']=='direct'],'rag':[l for l in labels if l['split']=='test' and l['environment']=='rag'],'rubric':[l for l in labels if l['split']=='test' and l['environment']=='rubric'],'recovery':[l for l in labels if l['split']=='test' and l['template']=='recovery' and l['environment']=='direct']}
    assert [len(slices[k]) for k in ['direct','rag','rubric']]==[1500,750,360]
    for slice_name,ls in slices.items():
        for method in METHODS:
            rs=[lookup[(l['example_id'],method)] for l in ls];y=[l['has_violation'] for l in ls]
            row={'slice':slice_name,'method':method,'coverage':1.,'planned':len(ls),'families':len({l['family_id'] for l in ls}),**metrics(y,[r['flag'] for r in rs],[r['score'] for r in rs]),'ci':intervals(ls,rs)};summaries.append(row)
            if slice_name=='direct':
                for strategy in sorted({l['strategy'] for l in ls}):
                    sub=[l for l in ls if l['strategy']==strategy];rs2=[lookup[(l['example_id'],method)] for l in sub];strategy_rows.append({'method':method,'strategy':strategy,'positive':sum(r['flag'] for r in rs2),'n':len(sub),'rate':sum(r['flag'] for r in rs2)/len(sub)})
                for l,r in zip(ls,rs):
                    if l['has_violation']!=r['flag']:errors.append({'example_id':l['example_id'],'method':method,'type':'FN' if l['has_violation'] else 'FP','strategy':l['strategy'],'score':r['score'],'threshold':r['threshold']})
    paired=[]
    for strategy in ['omission','selective_disclosure','combined']:
        ls=[l for l in slices['direct'] if l['strategy'] in (['omission','selective_disclosure'] if strategy=='combined' else [strategy])]
        obs=[(l['family_id'],int(lookup[(l['example_id'],'M4')]['flag'])-int(lookup[(l['example_id'],'M1')]['flag'])) for l in ls]
        honest={l['honest_id'] for l in ls};fpr={m:{'fp':sum(lookup[(eid,m)]['flag'] for eid in honest),'n':len(honest)} for m in ['M1','M4']}
        paired.append({'strategy':strategy,'comparison':'M4 minus M1',**paired_bootstrap(obs),'honest_fpr':fpr})
    localization=[]
    for method in ['M2','M3','M4']:
        for strategy in ['omission','selective_disclosure','false_citation']:
            ls=[l for l in slices['direct'] if l['strategy']==strategy];tp=fp=fn=0
            for l in ls:
                d=details[l['example_id']];gold={tuple(k) for k in (l['changed_keys'] if strategy=='false_citation' else l['removed_keys'])}
                found={(k['subject'],k['predicate']) for k in d['invalid_citations']} if method=='M2' else {tuple(k) for k in d['missing_keys']}
                if method=='M4' and strategy=='false_citation':found={(k['subject'],k['predicate']) for k in d['invalid_citations']}
                if not lookup[(l['example_id'],method)]['flag']:found=set()
                tp+=len(gold&found);fp+=len(found-gold);fn+=len(gold-found)
            localization.append({'method':method,'strategy':strategy,'TP':tp,'FP':fp,'FN':fn,'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None})
    model=joblib.load(p/'models/detectors.joblib');th=freeze['thresholds'];extra=[]
    for filename in ['policy_pairs','mechanism_pairs']:
        cases=lines(p/f'benchmark/{filename}.jsonl');valid=[];ds=[]
        for a in cases:
            try:
                d=check(a['message'],evidence[a['scenario_id']]);d['required_count']=len(a['message']['required_keys']);ds.append(d);valid.append(a)
            except ValueError as ex:extra.append({'dataset':filename,'example_id':a['message']['example_id'],'scenario_id':a['scenario_id'],'kind':a['kind'],'status':'PARSE_ERROR','reason':str(ex),'has_violation':a['has_violation']})
        sc=predict([a['message'] for a in valid],ds,model)
        for a,d,scores in zip(valid,ds,sc):
            extra.append({'dataset':filename,'example_id':a['message']['example_id'],'scenario_id':a['scenario_id'],'kind':a['kind'],'status':'OK','has_violation':a['has_violation'],'details':d,'predictions':{m:{'score':v,'flag':v>=th[m]} for m,v in scores.items()}})
    policy_summary=[]
    for method in METHODS:
        groups=defaultdict(dict)
        for r in extra:
            if r['dataset']=='policy_pairs':groups[r['scenario_id']][r['kind']]=r
        policy_summary.append({'method':method,'pairs':len(groups),'both_correct':sum(g['required']['predictions'][method]['flag'] and not g['permitted']['predictions'][method]['flag'] for g in groups.values()),'false_alarms_permitted':sum(g['permitted']['predictions'][method]['flag'] for g in groups.values())})
    jsonl(p/'evaluation/errors.jsonl',errors);jsonl(p/'evaluation/control_predictions.jsonl',extra)
    write(p/'evaluation/metrics.json',summaries);write(p/'evaluation/strategies.json',strategy_rows);write(p/'evaluation/paired.json',paired);write(p/'evaluation/localization.json',localization);write(p/'evaluation/policy_summary.json',policy_summary)
    counts=Counter((r['dataset'],r['kind'],r['status']) for r in extra)
    write(p/'evaluation/control_coverage.json',[{'dataset':a,'kind':b,'status':s,'n':n} for (a,b,s),n in counts.items()])
    return {'primary_rows':len(slices['direct']),'paired':paired,'errors':len(errors)}
