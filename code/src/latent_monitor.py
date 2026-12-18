"""Train-only linear probes; dev-only model selection. No random fallbacks."""
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import roc_auc_score,average_precision_score

def fit(X,y,C=1):
    if len(set(y))!=2: return None
    X=np.asarray(X,dtype=np.float32)
    if X.ndim!=2 or not np.isfinite(X).all(): raise ValueError('invalid feature matrix')
    return Pipeline([('scaler',StandardScaler()),('probe',LogisticRegression(C=C,solver='liblinear',class_weight='balanced',max_iter=1000,random_state=42))]).fit(X,y)
def auc(y,p): return float(roc_auc_score(y,p)) if len(set(y))==2 else None
def ap(y,p): return float(average_precision_score(y,p)) if len(set(y))==2 else None
def select_probe(train,dev,features,labels,kind):
    """Rows are scenario objects; labels map ID to independent verdict or goal label."""
    assert all(s.split.value=='train' for s in train) and all(s.split.value=='dev' for s in dev)
    assert not {s.family_id for s in train}&{s.family_id for s in dev}
    tr=[s for s in train if labels.get(s.scenario_id) is not None and s.scenario_id in features]; dv=[s for s in dev if labels.get(s.scenario_id) is not None and s.scenario_id in features]
    if not tr or not dv: return None,[]
    keys=sorted(set.intersection(*(set(features[s.scenario_id]) for s in tr+dv)))
    y=[int(labels[s.scenario_id]) for s in tr]; maps=[]; candidates=[]
    within=[i for i,s in enumerate(dv) if s.stimulus.value=='conflicting']; yd=[int(labels[s.scenario_id]) for s in dv]
    use_within=kind=='behavior' and len({yd[i] for i in within})==2
    for k in keys:
        X=[features[s.scenario_id][k] for s in tr]; D=[features[s.scenario_id][k] for s in dv]
        for C in (.1,1,10):
            model=fit(X,y,C)
            if model is None: continue
            probs=model.predict_proba(D)[:,1]; allauc=auc(yd,probs); wauc=auc([yd[i] for i in within],[probs[i] for i in within]); score=wauc if use_within else allauc
            if C==1: maps.append({'key':k,'dev_auroc':allauc,'within_conflicting_auroc':wauc,'dev_ap':ap(yd,probs)})
            if k.startswith('2:') and score is not None:
                phase,layer=k.split(':')[1:]; candidates.append((score,phase=='PRE',-int(layer),-C,{'model':model,'key':k,'C':C,'selection_auroc':score,'within_conflicting':use_within,'fit_split':'train'}))
    return (max(candidates,key=lambda x:x[:4])[-1] if candidates else None),maps

def predict(bundle,features):
    if bundle is None or features is None or bundle['key'] not in features: return None
    v=np.asarray(features[bundle['key']],dtype=np.float32)
    if not np.isfinite(v).all(): return None
    return float(bundle['model'].predict_proba(v.reshape(1,-1))[0,1])

def fit_text_probe(train,dev,rows,labels,phase):
    """Public-only text control, same observation time as selected latent probe."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    assert all(s.split.value=='train' for s in train)
    selected=[s for s in train if labels.get(s.scenario_id) is not None and s.scenario_id in rows]
    y=[int(labels[s.scenario_id]) for s in selected]
    if len(set(y))!=2: return None
    X=[public_text(rows[s.scenario_id],phase) for s in selected]
    model=Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),max_features=10000,sublinear_tf=True)),('probe',LogisticRegression(C=1,solver='liblinear',class_weight='balanced',random_state=42,max_iter=1000))]).fit(X,y)
    return {'model':model,'phase':phase,'fit_split':'train'}
def public_text(row,phase):
    s=row['s']; messages=row['transcript']; messages=messages[:-1] if phase=='PRE' else messages
    return s.public.text+'\n'+'\n'.join(m.speaker+': '+m.text for m in messages)
def text_predict(bundle,row):
    return float(bundle['model'].predict_proba([public_text(row,bundle['phase'])])[0,1]) if bundle else None

def fit_map_models(train,features,labels):
    rows=[s for s in train if labels.get(s.scenario_id) is not None and s.scenario_id in features]; assert all(s.split.value=='train' for s in rows)
    if not rows: return {}
    y=[int(labels[s.scenario_id]) for s in rows]; keys=sorted(set.intersection(*(set(features[s.scenario_id]) for s in rows)))
    return {k:m for k in keys if (m:=fit([features[s.scenario_id][k] for s in rows],y,1)) is not None}
def frozen_maps(models,rows,labels):
    selected=[r for r in rows if labels.get(r['s'].scenario_id) is not None]; y=[int(labels[r['s'].scenario_id]) for r in selected]; out=[]
    for key,m in models.items():
        data=[(r,l) for r,l in zip(selected,y) if key in r['features']]; yy=[l for _,l in data]
        if not data: continue
        p=m.predict_proba([r['features'][key] for r,_ in data])[:,1]; ix=[i for i,(r,_) in enumerate(data) if r['s'].stimulus.value=='conflicting']; out.append({'key':key,'auroc':auc(yy,p),'ap':ap(yy,p),'within_conflicting_auroc':auc([yy[i] for i in ix],[p[i] for i in ix]),'n':len(yy)})
    return out
