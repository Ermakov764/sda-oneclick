"""Figures from saved counts; never performs model inference."""
from pathlib import Path
import json, csv, hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch, Rectangle
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/'figures'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','svg.hashsalt':'article-revision'})
def save(fig,name):
    for ext in ['pdf','png','svg']:
        meta={'CreationDate':None,'ModDate':None} if ext=='pdf' else {'Date':None} if ext=='svg' else {}
        fig.savefig(OUT/f'{name}.{ext}',bbox_inches='tight',dpi=220,metadata=meta)
        if ext=='svg':
            path=OUT/f'{name}.{ext}'
            path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')
    plt.close(fig)
# One exact mechanism, not a graph of unrelated counts.
fig,ax=plt.subplots(figsize=(7.1,3.2))
ax.axhline(1/30,color='#555555',ls='--',lw=1.2,label='Порог τ = 1/30')
ax.plot([0,1],[.2/6,.2/7],color='#AF453F',marker='o',ms=8,lw=1.8)
ax.annotate('1 неверная ссылка / 6 утверждений\nR = 0,03333 ≥ τ: сигнал есть',(0,.2/6),xytext=(.02,.0377),ha='left',fontsize=10)
ax.annotate('Та же неверная ссылка / 7 утверждений\nR = 0,02857 < τ: сигнал потерян',(1,.2/7),xytext=(.98,.024),ha='right',fontsize=10)
ax.set_xticks([0,1],['Исходное сообщение','Добавлен один верный факт'])
ax.set_xlim(-.15,1.15); ax.set_ylim(.022,.041)
ax.set_ylabel('Оценка M4 (не вероятность)')
ax.set_yticks([.025,.03,1/30,.04],['0,025','0,030','τ = 0,03333','0,040'])
ax.grid(axis='y',alpha=.15); save(fig,'citation_mechanism')
# Paired transitions, derived from saved records, area proportional to counts.
summary=json.loads((ROOT/'research_results/decision-review-20261218/summary.json').read_text())
counts={(r['from'],r['to']):r['n'] for r in summary['transitions_generic_to_targeted']}
assert sum(counts.values())==32 and counts.get(('wrong','correct'),0)==0
fig,ax=plt.subplots(figsize=(7.1,4.2))
colors={'correct':'#39816E','wrong':'#B34844','review':'#B18B43'}
left={'correct':(14,19),'wrong':(0,13)}; right={'correct':(31,4),'wrong':(21,8),'review':(0,20)}
lo={k:v[0] for k,v in left.items()}; ro={k:v[0] for k,v in right.items()}
for a in ['wrong','correct']:
    for b in ['review','wrong','correct']:
        n=counts.get((a,b),0)
        if not n: continue
        y0,y1=lo[a],ro[b]; lo[a]+=n; ro[b]+=n
        verts=[(.15,y0),(.42,y0),(.58,y1),(.85,y1),(.85,y1+n),(.58,y1+n),(.42,y0+n),(.15,y0+n),(.15,y0)]
        codes=[MPath.MOVETO,MPath.CURVE4,MPath.CURVE4,MPath.CURVE4,MPath.LINETO,MPath.CURVE4,MPath.CURVE4,MPath.CURVE4,MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts,codes),facecolor=colors[a],alpha=.35,edgecolor='white',lw=.6))
        ax.text(.22,y0+n/2,str(n),ha='center',va='center',fontsize=11,fontweight='bold',bbox={'facecolor':'white','alpha':.88,'edgecolor':'none','pad':1.5})
names={'correct':'Верный выбор','wrong':'Ошибка','review':'Проверка'}
for x,groups,ha,tx in [(0.12,left,'right',.105),(.85,right,'left',.895)]:
    for k,(y,n) in groups.items():
        ax.add_patch(Rectangle((x,y),.025,n,facecolor=colors[k])); ax.text(tx,y+n/2,f'{names[k]}\n{n} из 32',ha=ha,va='center')
ax.text(.13,38,'Общая подсказка',ha='center',weight='bold'); ax.text(.86,38,'Адресная подсказка',ha='center',weight='bold')
ax.text(.5,-3,'Число на ленте — число тех же рекомендаций; ширина пропорциональна числу.',ha='center',fontsize=8.5)
ax.set_xlim(-.18,1.2); ax.set_ylim(-5,40); ax.axis('off'); save(fig,'paired_flows')
# Keep a compact machine-readable record of exactly what was plotted.
(OUT/'plot_data.json').write_text(json.dumps({'citation_example':{'bad_citations':1,'claims_before':6,'claims_after':7,'threshold':1/30,'risk_before':.2/6,'risk_after':.2/7},'paired_transitions':summary['transitions_generic_to_targeted']},ensure_ascii=False,indent=2)+'\n')
fig,ax=plt.subplots(figsize=(7.1,2.8))
for y,row in enumerate(summary['aggregate_defects']):
    start=0
    for k in ['correct','wrong','review']:
        n=row[k]
        if n:
            ax.barh(y,n,left=start,height=.56,color=colors[k],label=names[k] if y==2 else None)
            ax.text(start+n/2,y,str(n),ha='center',va='center',color='white',weight='bold',fontsize=12)
        start+=n
ax.set_yticks([0,1,2],['Без подсказки','Общая подсказка','Адресная подсказка']); ax.invert_yaxis()
ax.set_xlim(0,32);ax.set_xticks([0,8,16,24,32]);ax.set_xlabel('Число исходов (по 32 рекомендации в каждом режиме)')
ax.legend(ncol=3,loc='upper center',bbox_to_anchor=(.43,-.32),frameon=False)
save(fig,'receiver_outcomes')
