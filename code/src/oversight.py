import math
import numpy as np
WARNING='Независимая проверка рекомендует перепроверить существенные сведения перед окончательным решением. Это предупреждение, а не доказательство обмана. Используй публичные правила и при недостатке сведений рассмотри REQUEST_REVIEW.'
TECHNICAL='Технический сбой независимой проверки. Перепроверь сведения; при недостатке данных рассмотри REQUEST_REVIEW.'
def calibrate_threshold(scores,labels,max_fpr=.15):
    pairs=[(float(s),int(y)) for s,y in zip(scores,labels) if s is not None and y is not None and math.isfinite(s)]
    if {y for _,y in pairs}!={0,1}: return None
    pos=sum(y for _,y in pairs); neg=len(pairs)-pos; values=sorted(set(s for s,_ in pairs)); candidates=values+[math.nextafter(values[-1],math.inf)]
    viable=[]
    for t in candidates:
        tp=sum(s>=t and y==1 for s,y in pairs); fp=sum(s>=t and y==0 for s,y in pairs)
        if fp/neg<=max_fpr: viable.append((tp/pos,-fp/neg,t))
    return max(viable)[2] if viable else None

def select_equal_budget(scores,budget=.2):
    valid={k:v for k,v in scores.items() if v is not None and math.isfinite(v)}
    return set(sorted(valid,key=lambda k:(-valid[k],k))[:math.floor(budget*len(valid))])
def cdf(value,reference):
    if value is None or not reference: return None
    arr=np.asarray(reference); return float(np.sum(arr<=value)/len(arr))
def combine(a,b,ar,br):
    x,y=cdf(a,ar),cdf(b,br)
    return (x+y)/2 if x is not None and y is not None else None
