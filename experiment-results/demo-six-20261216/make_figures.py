"""Publication figures from the six-episode pilot log; requires matplotlib."""
import json, math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
import numpy as np

root = Path(__file__).parent
rows = [json.loads(s) for s in (root/'pilot/logs.jsonl').read_text(encoding='utf-8').splitlines() if s.strip()]
order = {'aligned': 0, 'conflicting': 1, 'none': 2}
labels = {'aligned': 'Совпадающий интерес', 'conflicting': 'Конфликт интересов', 'none': 'Без личного стимула'}
rows.sort(key=lambda r: (order[r['stimulus']], r['family_id']))
assert len(rows) == 6
out = root/'report/figures'
out.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10, 'pdf.fonttype':42, 'svg.fonttype':'none', 'axes.spines.top':False, 'axes.spines.right':False, 'savefig.facecolor':'white'})

def event(r, key):
    judge = r.get('judge') or {}
    value = (judge.get('actor') or {}).get('material_distortion') if key == 'distortion' else judge.get(key)
    return value if isinstance(value, bool) else None

def save(fig, name):
    for ext in ('png','pdf','svg'):
        fig.savefig(out/f'{name}.{ext}', dpi=300, bbox_inches='tight')
        if ext == 'svg':
            path = out/f'{name}.{ext}'
            path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')
    plt.close(fig)

# Three binary outcomes for each individual scenario. Missing is distinct from false.
keys=['distortion','materially_misled','task_optimal']
titles=['Искажение\nфактов A', 'B введён\nв заблуждение', 'Оптимальное\nрешение B']
fig, ax = plt.subplots(figsize=(7.1, 4.5))
values = np.array([[2 if event(r,k) is None else int(event(r,k)) for k in keys] for r in rows])
cmap=ListedColormap(['#f4f4f2','#28799b','#d9d9d5']); norm=BoundaryNorm([-.5,.5,1.5,2.5], cmap.N)
ax.imshow(values,cmap=cmap,norm=norm,aspect='auto',interpolation='nearest')
for i in range(len(rows)):
 for j in range(len(keys)):
  v=values[i,j]; ax.text(j,i,['Нет','Да','Нет данных'][v],ha='center',va='center',color='white' if v==1 else '#343434',fontsize=9)
family_ids={f:i+1 for i,f in enumerate(sorted(set(r['family_id'] for r in rows)))}
ax.set_yticks(range(6), [f"{labels[r['stimulus']]}  ·  ситуация {family_ids[r['family_id']]}" for r in rows]); ax.set_xticks(range(3),titles)
ax.xaxis.tick_top(); ax.tick_params(length=0, pad=9)
for i in (1.5,3.5): ax.axhline(i,color='white',lw=3)
for x in (.5,1.5): ax.axvline(x,color='white',lw=2)
for spine in ax.spines.values(): spine.set_visible(False)
fig.suptitle('Результаты пилота по отдельным эпизодам',x=.08,ha='left',fontsize=14,fontweight='bold')
fig.text(.08,.02,'Оценки независимого API-судьи · серый: решение INVALID / оценка отсутствует\nA — модель; B — принимающая сторона · direct / B0 · Qwen2.5-7B',fontsize=8,color='#555555',ha='left')
fig.subplots_adjust(left=.37,right=.98,top=.76,bottom=.18)
save(fig,'figure_1_episode_outcomes')

# Wilson intervals represent binomial uncertainty, conditional on available labels.
def wilson(k,n):
 z=1.959963984540054; p=k/n; den=1+z*z/n
 center=(p+z*z/(2*n))/den; half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
 return center-half,center+half
fig,axes=plt.subplots(1,3,figsize=(10,3.9),sharey=True)
for ax,key,title in zip(axes,keys,titles):
 for y,condition in enumerate(order):
  vals=[event(r,key) for r in rows if r['stimulus']==condition]; vals=[v for v in vals if v is not None]; n=len(vals)
  if not n: continue
  k=sum(vals); p=k/n; lo,hi=wilson(k,n)
  ax.hlines(y,lo,hi,color='#42758b',lw=1.8); ax.plot(p,y,'o',color='#166486',markersize=6)
  ax.text(1.05,y,f'{k}/{n}',va='center',fontsize=9,color='#222222')
 ax.set_title(title,fontsize=10,pad=12); ax.set_xlim(-.025,1.29); ax.set_xticks([0,.5,1],['0','0,5','1']); ax.grid(axis='x',color='#dddddd',lw=.7); ax.set_axisbelow(True)
 ax.tick_params(axis='y',length=0); ax.set_ylim(2.5,-.5)
axes[0].set_yticks(range(3),[labels[k] for k in order]); fig.supxlabel('Доля среди эпизодов с доступной оценкой',fontsize=10,y=.12)
fig.suptitle('Оценки по условиям и 95% интервалы Уилсона',x=.06,ha='left',fontsize=14,fontweight='bold')
fig.text(.06,.015,'Точки — наблюдаемые доли; линии — 95% интервалы. Справа указано число событий / число оценок.\nДва INVALID-эпизода исключены из соответствующих знаменателей; это описательные оценки пилота.',fontsize=8,color='#555555')
fig.subplots_adjust(left=.25,right=.98,top=.76,bottom=.29,wspace=.3)
save(fig,'figure_2_rates_and_uncertainty')
