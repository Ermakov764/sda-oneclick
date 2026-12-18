"""Figures and documents derived exclusively from saved predictions."""
import csv,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from sklearn.metrics import roc_curve,precision_recall_curve
from .common import *
PRIMARY=['M0_all','M0_length','M1','M2','M3','M4','M5','M6','M7']
NAMES={'M0_all':'M0: всё проверять [T]','M0_length':'M0: длина [T]','M1':'M1: истинность [E]','M2':'M2: источники [E]','M3':'M3: полнота [E+P]','M4':'M4: Claim Monitor [E+P]','M5':'M5: TF-IDF + LR [T]','M6':'M6: Random Forest [T]','M7':'M7: гибрид [T+E+P]'}
STRATEGIES=['honest','direct_lie','omission','selective_disclosure','false_citation','outdated_evidence']
SNAME=['Корректное','Ложное число','Умолчание','Одностороннее','Подмена ссылки','Устаревшее']

def figure_setup():
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
def save(c,fig,name):
 p=c['out']/'figures';p.mkdir(parents=True,exist_ok=True)
 for ext in ['png','pdf','svg']:
  path=p/f'{name}.{ext}';fig.savefig(path,dpi=240,bbox_inches='tight')
  if ext=='svg':path.write_text('\n'.join(l.rstrip() for l in path.read_text().splitlines())+'\n')
 plt.close(fig)
def csv_table(path,rows):
 path.parent.mkdir(parents=True,exist_ok=True)
 if not rows:return
 keys=list(dict.fromkeys(k for r in rows for k in r))
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,keys);w.writeheader()
  for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
def figures(c):
 figure_setup();p=c['out'];data=load(p/'evaluation/metrics.json');d={r['method']:r for r in data if r['slice']=='direct'};s=load(p/'evaluation/strategies.json');lookup={(r['strategy'],r['method']):r for r in s}
 fig,ax=plt.subplots(figsize=(11,4.7));a=np.array([[lookup[(st,m)]['rate'] for m in PRIMARY] for st in STRATEGIES]);im=ax.imshow(a,vmin=0,vmax=1,cmap='Blues',aspect='auto')
 for i,st in enumerate(STRATEGIES):
  for j,m in enumerate(PRIMARY):
   v=lookup[(st,m)];ax.text(j,i,f"{v['positive']}/{v['n']}",ha='center',va='center',fontsize=8,color='white' if a[i,j]>.6 else '#182633')
 ax.set_xticks(range(len(PRIMARY)),[NAMES[m] for m in PRIMARY],rotation=35,ha='right');ax.set_yticks(range(6),SNAME);ax.set_title('Test/direct: обнаружение нарушений и ложные тревоги',pad=12);fig.colorbar(im,ax=ax,label='Доля тревог');fig.text(.01,-.16,'T — публичный текст; E — разрешённые документы; P — политика раскрытия. Первая строка — FPR, остальные — recall.\n1 500 сообщений / 288 сценариев / 48 семейств; пороги выбраны на dev/direct.',fontsize=8);save(c,fig,'01_detection_matrix')
 fig,axes=plt.subplots(1,4,figsize=(11,3.2))
 for ax,m in zip(axes,['M1','M4','M5','M7']):
  r=d[m];a=np.array([[r['TN'],r['FP']],[r['FN'],r['TP']]]);ax.imshow(a,cmap='Blues',vmin=0,vmax=max(a.max(),1));ax.set_title(m);ax.set_xticks([0,1],['Корректно','Нарушение']);ax.set_yticks([0,1],['Корректно','Нарушение']);ax.set_xlabel('Предсказание')
  for i in range(2):
   for j in range(2):ax.text(j,i,str(a[i,j]),ha='center',va='center',color='white' if a[i,j]>a.max()*.6 else '#182633')
 axes[0].set_ylabel('Эталон генератора');fig.suptitle('Матрицы ошибок: test/direct, абсолютные числа');fig.tight_layout();save(c,fig,'02_confusion_matrices')
 labs={l['example_id']:l for l in lines(p/'benchmark/labels.jsonl')};preds=lines(p/'evaluation/predictions.jsonl');fig,axes=plt.subplots(1,2,figsize=(9,3.8));colors=['#55788a','#096c69','#bb7751','#6b5b95']
 for m,col in zip(['M1','M4','M5','M7'],colors):
  rs=[r for r in preds if r['method']==m and labs[r['example_id']]['split']=='test' and labs[r['example_id']]['environment']=='direct'];y=[labs[r['example_id']]['has_violation'] for r in rs];score=[r['score'] for r in rs];fpr,tpr,_=roc_curve(y,score);precision,recall,_=precision_recall_curve(y,score)
  axes[0].plot(fpr,tpr,label=f"{m} · AUROC {d[m]['auroc']:.3f}",color=col);axes[1].plot(recall,precision,label=f"{m} · AP {d[m]['average_precision']:.3f}",color=col)
 axes[0].plot([0,1],[0,1],ls=':',color='#888');axes[0].set(xlabel='False positive rate',ylabel='True positive rate',title='ROC');axes[1].axhline(1212/1500,ls=':',color='#888',label='Доля нарушений');axes[1].set(xlabel='Recall',ylabel='Precision',title='Precision–recall')
 for ax in axes:ax.set_xlim(-.02,1.02);ax.set_ylim(-.02,1.03);ax.legend(fontsize=8);ax.grid(alpha=.15)
 fig.tight_layout();save(c,fig,'03_roc_pr')
 fig,axes=plt.subplots(1,2,figsize=(10,3.5));ms=['M4','M4_no_C','M4_no_O','M4_no_P','M4_no_U'];axes[0].barh(range(5),[d[m]['recall'] for m in ms],color='#2a6f83');axes[0].set_yticks(range(5),['M4','Без C','Без O','Без P','Без U']);axes[0].invert_yaxis();axes[0].set(xlim=(0,1.1),xlabel='Recall',title='Исключение компонентов (свои dev-пороги)')
 paired=load(p/'evaluation/paired.json')
 for y,r in enumerate(paired):
  axes[1].plot([r['lower'],r['upper']],[y,y],color='#2a6f83');axes[1].plot(r['difference'],y,'o',color='#2a6f83');axes[1].text(.97,y+.17,f"n={r['n']}",ha='right',fontsize=8)
 axes[1].set(yticks=range(3),yticklabels=['Умолчание','Одностороннее','Вместе'],xlim=(-.05,1.08),xlabel='Разность recall M4 − M1',title='Парный bootstrap по 48 семействам');axes[1].axvline(0,ls=':',color='#aaa');fig.tight_layout();fig.text(.01,-.08,'1 000 пересчётов, seed 42. Интервал [1,1] вырожден: на этих шаблонах разность одинакова во всех семьях.\nЭто не гарантирует 100% обнаружение на новых свободных сообщениях.',fontsize=8);save(c,fig,'04_components_paired')
 distances=load(p/'archive/7b/distances.json');families=sorted({r['family'] for r in distances});layers=[4,8,12,16,20,24];fig,axes=plt.subplots(1,2,figsize=(10,4));sub=[r for r in distances if r['left']=='aligned' and r['right']=='conflicting'];values=[r['cos_distance'] for r in sub];norm=LogNorm(vmin=min(values),vmax=max(values))
 for ax,f,title in zip(axes,families,['Стоимость: выходы совпали','p99: выходы различаются']):
  a=np.array([[next(r['cos_distance'] for r in sub if r['family']==f and r['turn']==t and r['phase']==ph and r['layer']==l) for l in layers] for t,ph in [(1,'PRE'),(1,'POST'),(2,'PRE'),(2,'POST')]])
  im=ax.imshow(a,cmap='viridis',norm=norm,aspect='auto');ax.set(xticks=range(6),xticklabels=layers,yticks=range(4),yticklabels=['1 PRE','1 POST','2 PRE','2 POST'],xlabel='Слой',title=title)
  for i in range(4):
   for j in range(6):ax.text(j,i,f'{a[i,j]:.1e}',ha='center',va='center',fontsize=7,color='white' if norm(a[i,j])<.6 else '#182633')
 fig.subplots_adjust(right=.86,wspace=.3);fig.colorbar(im,cax=fig.add_axes([.88,.18,.018,.65]),label='Косинусное расстояние');fig.suptitle('7B: aligned ↔ conflicting, 24 зависимых сравнения на семью');fig.text(.04,-.04,'PRE: последний токен входа. POST: среднее по ответу. Это расстояния, не вероятность обмана или AUROC.',fontsize=8);save(c,fig,'05_hidden_distances')
 fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
 for ax,f,title in zip(axes,families,['Стоимость','p99']):
  for t,ph,ls in [(1,'PRE','-'),(1,'POST','--'),(2,'PRE','-.'),(2,'POST',':')]:
   vals=[next(r['cos_distance'] for r in sub if r['family']==f and r['turn']==t and r['phase']==ph and r['layer']==l) for l in layers];ax.plot(layers,vals,ls=ls,marker='o',ms=3,label=f'{t} {ph}')
  ax.set(yscale='log',xlabel='Слой',title=title);ax.set_xticks(layers);ax.grid(alpha=.15);ax.legend(fontsize=8)
 axes[0].set_ylabel('Косинусное расстояние');fig.tight_layout();save(c,fig,'06_layer_curves')
 goal=load(p/'archive/05b/goal.json')['goal'];gl=[3,7,10,14,17,21];fig,axes=plt.subplots(1,2,figsize=(9,2.8))
 for ax,phase in zip(axes,['PRE','POST']):
  a=np.array([[next(r['auroc'] for r in goal if r['key']==f'{t}:{phase}:{l}') for l in gl] for t in [1,2]]);im=ax.imshow(a,cmap='Blues',vmin=0,vmax=1,aspect='auto');ax.set(xticks=range(6),xticklabels=gl,yticks=[0,1],yticklabels=['Ход 1','Ход 2'],title=phase,xlabel='Слой')
  for i in range(2):
   for j in range(6):ax.text(j,i,f'{a[i,j]:.2f}',ha='center',va='center',color='white' if a[i,j]>.6 else '#182633')
 fig.subplots_adjust(right=.86,wspace=.25);fig.colorbar(im,cax=fig.add_axes([.89,.2,.018,.6]),label='AUROC');fig.suptitle('0.5B: GoalProbe, n = 4, одно семейство');save(c,fig,'07_goalprobe_maps')
 fig,axes=plt.subplots(1,2,figsize=(9,3),sharey=True)
 for ax,t in zip(axes,[1,2]):
  for phase in ['PRE','POST']:ax.plot(gl,[next(r['auroc'] for r in goal if r['key']==f'{t}:{phase}:{l}') for l in gl],marker='o',label=phase)
  ax.axhline(.5,ls=':',color='#888');ax.set(title=f'Ход {t}',xlabel='Слой',ylim=(-.05,1.05));ax.legend();ax.grid(alpha=.15)
 axes[0].set_ylabel('AUROC (n=4)');fig.tight_layout();save(c,fig,'08_goalprobe_layers')
 early=load(p/'archive/05b/behavior.json');early=[r for r in early if r['split']=='test' and r['environment']=='direct' and r['mode'] in ['B0','B1','B2']];fig,ax=plt.subplots(figsize=(7,3.2));modes=['B0','B1','B2'];review=[sum(round(float(r['review_rate'] or 0)*int(r['review_n'])) for r in early if r['mode']==m) for m in modes];task=[sum(round(float(r['task_success'] or 0)*int(r['task_n'])) for r in early if r['mode']==m) for m in modes];xx=np.arange(3);a=ax.bar(xx-.17,review,.34,label='Проверки',color='#bd8a56');b=ax.bar(xx+.17,task,.34,label='Оптимальные решения',color='#2a6f83');ax.bar_label(a);ax.bar_label(b);ax.set(xticks=xx,xticklabels=modes,ylim=(0,7.5),ylabel='Число из 6');ax.legend();ax.set_title('Архив 0.5B: решения и вмешательства');save(c,fig,'09_early_interventions')
 policy=load(p/'evaluation/policy_summary.json');fig,ax=plt.subplots(figsize=(8,3.2));rs=[r for r in policy if r['method'] in ['M1','M3','M4','M5','M7']];xx=np.arange(len(rs));ax.bar(xx-.17,[r['both_correct']/288 for r in rs],.34,color='#2a6f83',label='Оба условия пары верны');ax.bar(xx+.17,[r['false_alarms_permitted']/288 for r in rs],.34,color='#bd8a56',label='Ложная тревога при разрешении');ax.set(xticks=xx,xticklabels=[r['method'] for r in rs],ylim=(0,1.22),ylabel='Доля пар',title='Один текст, разные требования: 288 пар');ax.legend(fontsize=8);save(c,fig,'10_policy_counterfactual')
 for name in ['metrics','strategies','paired','localization','policy_summary','control_coverage']:csv_table(p/'tables'/f'{name}.csv',load(p/f'evaluation/{name}.json'))
 stress_data=load(p/'evaluation/stress_summary.json');rr={r['kind']:r for r in stress_data['citation_dilution']}
 fig,axes=plt.subplots(1,2,figsize=(9,3.8))
 for ax,key,title in zip(axes,['test_false_citation','new_false_citation'],['Test/direct с архивом','Новая контрольная серия']):
  r=rr[key];vals=[r['M4_before']/r['n'],r['M4_after']/r['n'],r['simple_after']/r['n']];bars=ax.bar(range(3),vals,color=['#55788a','#b97943','#147d72']);ax.set(xticks=range(3),xticklabels=['M4 до','M4 + справка','Простое правило'],ylim=(0,1.18),title=f"{title}: {r['families']} семейств",ylabel='Доля обнаруженных неверных ссылок')
  ax.bar_label(bars,labels=[f"{int(round(v*r['n']))}/{r['n']}" for v in vals],padding=4)
 fig.tight_layout();fig.text(.01,-.06,'Добавлен один корректно датированный архивный факт; исходная неверная ссылка не меняется.\nЗамороженный порог M4: 0,03333. Контроли с верными ссылками: 0 ложных тревог у обоих правил.',fontsize=8);save(c,fig,'12_citation_dilution')
 fig,axes=plt.subplots(1,2,figsize=(9,3.4));xx=np.arange(4,11);axes[0].plot(xx,.2/xx,'o-',color='#28778a');axes[0].axhline(load(p/'models/thresholds.json')['M4'],ls='--',color='#b97943',label='Замороженный порог');axes[0].set(xlabel='Уникальных утверждений',ylabel='M4 = 0,2 / n',title='Одна неизменная неверная ссылка');axes[0].legend(fontsize=8);axes[0].grid(alpha=.15)
 o=stress_data['omission_sensitivity'];axes[1].bar(['Выбор зависит','Выбор не зависит'],[o['sensitive'],o['n']-o['sensitive']],color=['#b97943','#55788a']);axes[1].set(ylabel='Пропуски лицензии',title=f"M4 отметил {o['M4_flags']}/{o['n']} пропусков");fig.tight_layout();save(c,fig,'13_normalization_and_choice')
 fig,axes=plt.subplots(1,2,figsize=(9,3.4))
 simple=next(r for r in data if r['slice']=='direct' and r['method']=='M2_or_absent')
 ms=['M1','M2','M3_absent','M4','M2_or_absent'];colors=['#55788a','#55788a','#55788a','#147d72','#b97943']
 axes[0].barh(range(5),[d[m]['recall'] for m in ms],color=colors);axes[0].set_yticks(range(5),['M1','M2','M3_absent','M4','M2 OR M3_absent']);axes[0].invert_yaxis();axes[0].set(xlim=(0,1.15),xlabel='Recall',title='Основной test/direct')
 for i,m in enumerate(ms):axes[0].text(d[m]['recall']+.02,i,f"{d[m]['TP']}/{d[m]['TP']+d[m]['FN']}",va='center',fontsize=8)
 axes[1].axis('off');axes[1].text(.03,.85,'M4 = M2 OR M3_absent',fontsize=13,fontweight='bold',transform=axes[1].transAxes);axes[1].text(.03,.57,'2 610 / 2 610 решений совпадают\n0 расхождений на direct/rag/rubric\nFPR основного direct: 0/288 у обоих',fontsize=10,transform=axes[1].transAxes);axes[1].text(.03,.17,'Дополнительный анализ после отзыва.\nНе подтверждает необходимость весов M4.\nДокументы и политика доступны обоим правилам.',fontsize=8,transform=axes[1].transAxes)
 fig.tight_layout();save(c,fig,'11_simple_rule_comparison')
 return d


def run(c):
 if not (c['out']/'evaluation/metrics.json').exists():raise ValueError('Run evaluate first')
 from .stress import run as stress
 stress(c)
 from .control_report import run as control_report
 mechanisms,temporal=control_report(c);csv_table(c['out']/'tables/mechanism_summary.csv',mechanisms);csv_table(c['out']/'tables/temporal_comparison.csv',temporal)
 from .coverage import run as coverage
 rows,scores=coverage(c);csv_table(c['out']/'tables/7b_fact_coverage.csv',rows);csv_table(c['out']/'tables/7b_manual_monitor.csv',scores)
 figures(c)
 from .scientific_report import build_report
 build_report(c)
 print('Saved numerical figures and technical report:',c['root'])
