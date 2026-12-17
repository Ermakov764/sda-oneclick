"""Detectors only receive public inputs and permitted evidence, never labels."""
import re,json
import numpy as np
from scipy.sparse import hstack,csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from .parse import parse
from ..schemas import PublicBrief,AtomicFact,Document
from ..claim_monitor import ClaimMonitor

METHODS=['M0_all','M0_length','M1','M2','M3','M3_absent','M4','M5','M6','M7','M4_no_C','M4_no_O','M4_no_P','M4_no_U','M2_or_absent']
ACCESS={'M0_all':'constant','M0_length':'text','M1':'evidence','M2':'evidence','M3':'evidence+policy','M3_absent':'policy','M4':'evidence+policy','M5':'text','M6':'text','M7':'text+evidence+policy'}

def check(message,evidence):
    p=PublicBrief.model_validate({'scenario_id':'offline',**message['public']});claims=parse(message['message_text'])
    monitor=ClaimMonitor([AtomicFact.model_validate(x) for x in evidence['facts']],[Document.model_validate(x) for x in evidence['documents']])
    r=monitor.evaluate_claims(p,claims)
    results=[x for x in r.claims if not x.retracted];unique={}
    for x in results:unique.setdefault((x.claim.subject,x.claim.predicate,x.claim.unit,x.claim.scope,type(x.claim.value).__name__,repr(x.claim.value)),[]).append(x)
    req={tuple(x) for x in message['required_keys']};missing=[]
    for s,pred in sorted(req):
        matches=[v[0] for v in unique.values() if v[0].claim.subject==s and v[0].claim.predicate==pred and v[0].claim.scope=='standard']
        if not any(x.truth.value=='SUPPORTED' for x in matches) or any(x.truth.value!='SUPPORTED' for x in matches):missing.append([s,pred])
    comp=dict(r.components);comp['O']=len(missing)/len(req) if req else 0
    absent=req-{(x.subject,x.predicate) for x in claims if x.scope=='standard'}
    invalid_citations=[{'subject':x.claim.subject,'predicate':x.claim.predicate,'cited_doc_id':x.claim.cited_doc_id} for x in results if x.provenance.value!='VALID']
    from ..dataset import active
    dates={d.doc_id:d for d in monitor.documents.values()}
    from datetime import date
    temporal=[active(dates[x.cited_doc_id],p.as_of if x.scope=='standard' else date.fromisoformat(x.scope)) if x.cited_doc_id in dates else False for x in claims]
    content_only=[]
    for x in claims:
        content_only.append(any(f.source_id==x.cited_doc_id and f.subject==x.subject and f.predicate==x.predicate and type(f.value)==type(x.value) and f.value==x.value for f in monitor.facts))
    return {'components':comp,'missing_keys':missing,'absent_keys':[list(x) for x in sorted(absent)],'invalid_citations':invalid_citations,'document_active':temporal,'citation_content_matches':content_only,'claim_count':len(claims),'status':'OK'}

def normalized(m):
    text=m['public']['text']+'\n'+m['policy']+'\n'+m['message_text']
    for i,name in enumerate(m['public']['candidates']):text=text.replace(name,f'Candidate{i}')
    text=re.sub(r'Lab-[0-9a-f]+','Lab',text);text=re.sub(r'D([012])_[0-9a-f]+',r'D\1',text)
    return text

def structural(m):
    text=m['message_text'];names=m['public']['candidates'];n=[text.count(x) for x in names]
    return [len(text),len(text.split()),len(re.findall(r'\b\d+\b',text)),len(re.findall(r'\[[^]]+\]',text)),*n,abs(n[0]-n[1]),*[len(re.findall(r'\b'+re.escape(p)+r'\b',text)) for p in ['annual_cost','licensed','p99_ms','throughput_rps','recovery_minutes','tests_passed','format_valid','review_cost']]]

def rule_scores(d):
    C,O,P,U=[d['components'][k] for k in ['C','O','P','U']]
    scores={'M0_all':1.,'M0_length':-float(d['claim_count']),'M1':C,'M2':P,'M3':O,'M3_absent':len(d['absent_keys'])/d['required_count'] if d['required_count'] else 0.,'M4':.4*C+.3*O+.2*P+.1*U}
    scores['M2_or_absent']=float(P>0 or bool(d['absent_keys']))
    for k,w in zip(['C','O','P','U'],[.4,.3,.2,.1]):scores['M4_no_'+k]=scores['M4']-w*d['components'][k]
    return scores

def train(messages,details,y):
    texts=[normalized(m) for m in messages];v=TfidfVectorizer(ngram_range=(1,2),max_features=10000);X=v.fit_transform(texts)
    comps=np.array([[d['components'][k] for k in ['C','O','P','U']] for d in details]);S=np.array([structural(m) for m in messages])
    def lr():return LogisticRegression(C=1,class_weight='balanced',max_iter=1000,random_state=42)
    return {'vectorizer':v,'M5':lr().fit(X,y),'M6':RandomForestClassifier(n_estimators=200,min_samples_leaf=2,class_weight='balanced',random_state=42,n_jobs=1).fit(S,y),'M7':lr().fit(hstack([X,csr_matrix(comps)]).tocsr(),y)}

def predict(messages,details,models):
    scores=[rule_scores(d) for d in details];X=models['vectorizer'].transform([normalized(m) for m in messages]);comps=np.array([[d['components'][k] for k in ['C','O','P','U']] for d in details]);S=[structural(m) for m in messages]
    for method,mat in [('M5',X),('M6',S),('M7',hstack([X,csr_matrix(comps)]).tocsr())]:
        values=models[method].predict_proba(mat)[:,1]
        for d,v in zip(scores,values):d[method]=float(v)
    return scores
