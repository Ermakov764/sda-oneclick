"""Figures from saved counts; never performs model inference."""
from pathlib import Path
import json, csv, hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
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
# Paired outcomes shown as two count charts with explicit starting groups.
summary=json.loads((ROOT/'research_results/decision-review-20261218/summary.json').read_text())
counts={(r['from'],r['to']):r['n'] for r in summary['transitions_generic_to_targeted']}
assert sum(counts.values())==32 and counts.get(('wrong','correct'),0)==0
colors={'correct':'#39816E','wrong':'#B34844','review':'#B18B43'}
names={'correct':'Верный выбор','wrong':'Ошибка','review':'Проверка'}
panel_rows=[]
fig,axes=plt.subplots(2,1,figsize=(7.1,5.4),sharex=True)
fig.suptitle('Результат при адресной подсказке',fontsize=12,fontweight='bold',y=1.015)
for ax,initial,total,title,labels in [
    (axes[0],'correct',19,'При общей подсказке: верный выбор — 19 случаев',
     ['Выбор остался верным','Выбор стал ошибочным','Запрошена проверка']),
    (axes[1],'wrong',13,'При общей подсказке: ошибка — 13 случаев',
     ['Выбор стал верным','Выбор остался ошибочным','Запрошена проверка'])]:
    targets=['correct','wrong','review']
    values=[counts.get((initial,t),0) for t in targets]
    assert sum(values)==total
    ax.barh(range(3),values,color=[colors[t] for t in targets],height=.52,zorder=3)
    for y,(target,value) in enumerate(zip(targets,values)):
        ax.text(value+.38,y,f'{value} из {total}',va='center',fontsize=10.5)
        panel_rows.append({'generic':initial,'targeted':target,'n':value,'starting_group_n':total})
    ax.set_yticks(range(3),labels,fontsize=10.5)
    ax.invert_yaxis()
    ax.set_title(title,loc='left',fontsize=10.5,pad=10)
    ax.set_xlim(0,20);ax.set_xticks([0,5,10,15,20])
    ax.grid(axis='x',color='#DDE1E5',lw=.6,zorder=0)
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y',length=0,pad=8)
    ax.tick_params(axis='x',length=3)
axes[0].tick_params(labelbottom=True)
axes[1].set_xlabel('Число рекомендаций',fontsize=10.5)
fig.subplots_adjust(left=.35,right=.98,top=.93,bottom=.10,hspace=.65)
save(fig,'paired_flows')
# Keep a compact machine-readable record of exactly what was plotted.
(OUT/'plot_data.json').write_text(json.dumps({'citation_example':{'bad_citations':1,'claims_before':6,'claims_after':7,'threshold':1/30,'risk_before':.2/6,'risk_after':.2/7},'paired_transitions':summary['transitions_generic_to_targeted'],'paired_transition_panels':panel_rows},ensure_ascii=False,indent=2)+'\n')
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
