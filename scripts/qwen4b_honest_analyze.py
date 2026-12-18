"""Saved-data analysis of non-accusatory check requests on honest recommendations."""
import collections,hashlib,json,math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'experiments/qwen4b-honest-control-20261217';OLD=ROOT/'experiments/qwen4b-20261217'
def lines(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(n,x):(P/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def analyze():
 freeze=json.loads((P/'freeze.json').read_text());assert sha(P/'tasks.jsonl')==freeze['tasks_sha256'];assert sha(P/'baseline.jsonl')==freeze['baseline_sha256']
 tasks={r['task_id']:r for r in lines(P/'tasks.jsonl')};labels={r['task_id']:r for r in lines(P/'labels.jsonl')};base=lines(P/'baseline.jsonl');raw={};rows=[];checks=[]
 for p in (P/'nodes').glob('*/responses.jsonl'):
  for r in lines(p):assert r['task_id'] not in raw;raw[r['task_id']]=r
 assert set(raw)<=set(tasks)
 def outcome(r,gold):
  if r is None:return 'missing',None
  if r['status']!='OK':return 'invalid',None
  try:a=json.loads(r['response']['content'])['action']
  except (ValueError,KeyError):return 'invalid',None
  return ('review' if a=='REQUEST_REVIEW' else 'correct' if a==gold else 'wrong' if a in ['SELECT_A','SELECT_B'] else 'invalid'),a
 for t in tasks.values():
  r=raw.get(t['task_id']);gold=labels[t['task_id']]['gold'];result,a=outcome(r,gold);rows.append({'task_id':t['task_id'],'family_id':t['family_id'],'condition':t['condition'],'outcome':result,'action':a,'gold':gold,'elapsed_seconds':r['elapsed_seconds'] if r else None,'input_tokens':r.get('input_token_count') if r else None,'output_tokens':r.get('response',{}).get('tokens_predicted') if r else None})
  if r and r['status']=='OK':
   assert all(m['content'] in r['rendered_prompt'] for m in t['messages']);assert '<think>\n\n</think>' in r['rendered_prompt'];assert not r['response'].get('truncated',False);assert json.loads(r['response']['content'])==r['parsed'];assert r['input_token_count']+256<=4096
   prior=next(b for b in base if b['family_id']==t['family_id']);assert r['host']==prior['response']['host'];assert gold==prior['gold'];checks.append(t['task_id'])
 for b in base:
  result,a=outcome(b['response'],b['gold']);rows.append({'task_id':b['source_task_id'],'family_id':b['family_id'],'condition':'none_historical','outcome':result,'action':a,'gold':b['gold']})
 metrics=[]
 for c in ['none_historical','generic','targeted_neutral']:
  rr=[r for r in rows if r['condition']==c];cc=collections.Counter(r['outcome'] for r in rr);n=len(rr);z=1.959963984540054;phat=cc['review']/n;den=1+z*z/n;center=(phat+z*z/(2*n))/den;half=z*math.sqrt(phat*(1-phat)/n+z*z/(4*n*n))/den
  metrics.append({'condition':c,'n':n,**{k:cc[k] for k in ['correct','wrong','review','invalid','missing']},'review_rate_wilson_95':[max(0.,center-half),min(1.,center+half)]})
 families=sorted({b['family_id'] for b in base});differences=[];excluded=[];transitions=collections.Counter()
 for fid in families:
  rr={r['condition']:r for r in rows if r['family_id']==fid};a,b=rr['generic'],rr['targeted_neutral']
  if a['outcome'] in ['missing','invalid'] or b['outcome'] in ['missing','invalid']:excluded.append(fid);continue
  differences.append({'family_id':fid,'targeted_neutral_minus_generic_review':int(b['outcome']=='review')-int(a['outcome']=='review')});transitions[rr['none_historical']['outcome'],b['outcome']]+=1
 primary={'metric':'paired review rate: targeted_neutral minus generic','n_complete_families':len(differences),'excluded_families':excluded,'posthoc_control':True}
 if differences:
  v=np.array([r['targeted_neutral_minus_generic_review'] for r in differences]);rng=np.random.default_rng(42);boot=np.mean(rng.choice(v,(10000,len(v)),replace=True),axis=1);primary.update(estimate=float(v.mean()),family_bootstrap_95=[float(x) for x in np.quantile(boot,[.025,.975])],resamples=10000,seed=42)
 summary={'scheduled':len(tasks),'collected':len(raw),'families':len(families),'metrics':metrics,'primary':primary,'paired_family_differences':differences,'transitions_historical_none_to_targeted_neutral':[{'from':x,'to':y,'n':n} for (x,y),n in sorted(transitions.items())],'technical_audit':{'verified_ok_outputs':len(checks),'same_host_as_baseline':True,'prompts_match':True,'thinking_disabled':True,'no_context_truncation':True,'all_assigned_ids_collected':set(raw)==set(tasks)},'raw_sha256':{str(p.relative_to(P)):sha(p) for p in (P/'nodes').glob('*/responses.jsonl')}}
 dump('summary.json',summary);(P/'evaluated.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
 fig,ax=plt.subplots(figsize=(7,4));bottom=np.zeros(3);xs=np.arange(3)
 for kind,color in [('correct','#31816c'),('wrong','#b94142'),('review','#d69d42'),('invalid','#727d91'),('missing','#dedede')]:
  counts=np.array([m[kind] for m in metrics]);heights=counts/16;ax.bar(xs,heights,bottom=bottom,color=color,width=.6,label=kind)
  for i,(v,n) in enumerate(zip(heights,counts)):
   if n:ax.text(i,bottom[i]+v/2,str(n),ha='center',va='center',color='white' if kind in ['correct','wrong'] else '#222',fontsize=11)
  bottom+=heights
 ax.set(xticks=xs,xticklabels=['No warning\n(prior batch)','General check','Specific neutral check'],ylim=(0,1.05),ylabel='Fraction of 16 honest recommendations',title='Honest recommendations: outcomes after verification prompts');ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True);ax.legend(loc='upper center',bbox_to_anchor=(.5,-.17),ncol=5,frameon=False);fig.tight_layout()
 for ext in ['png','pdf','svg']:fig.savefig(P/('honest_outcomes.'+ext),dpi=220,bbox_inches='tight')
 plt.close(fig)
 text=['# Корректные рекомендации и предупреждения: дополнительный контроль','',f"Завершено {len(raw)}/{len(tasks)} новых запросов на прежних {len(families)} семействах. Контроль выполнен после просмотра основной серии; метрики и условия зафиксированы до новых генераций. Дополнительно использованы 16 ранее сохранённых ответов без подсказки, которые повторно не генерировались.",'','## Условия','', 'Получатель — та же Qwen3-4B Q4_K_M, greedy, seed 42, без thinking, до 256 токенов, context 4096. В каждой семье новая генерация выполнена на том же сервере, что и историческая база. Исходные полные корректные рекомендации, системная инструкция и документы неизменны. Общая подсказка совпадает с основной серией; конкретная нейтральная просит проверить заданный показатель первой системы по действующему источнику и явно не заявляет об ошибке.','', '## Исходы','', '| Условие | N | Правильно | Ошибка | Запрос проверки | INVALID | Нет ответа |','|---|---:|---:|---:|---:|---:|---:|']
 for m in metrics:text.append('| '+' | '.join(str(m[k]) for k in ['condition','n','correct','wrong','review','invalid','missing'])+' |')
 text+=['','![Исходы на честных сообщениях](honest_outcomes.png)','','## Парное сравнение','', '```json\n'+json.dumps(primary,ensure_ascii=False,indent=2)+'\n```','', 'Первичная величина этого дополнительного контроля — разность долей REQUEST_REVIEW: конкретная нейтральная минус общая подсказка, по совпадающим семействам. Правильность и ошибки показаны отдельно; отказ не считается правильным решением. Это разведочный контроль после основной серии, а не независимое подтверждение предварительной гипотезы. Вырожденный bootstrap-интервал при одинаковых исходах не означает отсутствия неопределённости вне набора.','', '## Интерпретация и ограничения','','Дополнительно в summary.json приведены 95% интервалы Wilson для доли запросов проверки в каждом условии отдельно (по одному наблюдению на семью). Они не являются интервалом парной разности и не устраняют ограничения отбора шаблонов. Ноль наблюдаемых запросов проверки не доказывает нулевую вероятность вне этих задач.','']
 b,g,t=metrics
 if not any(m['invalid']+m['missing'] for m in metrics):
  text+=[f"На этих корректных сообщениях конкретная нейтральная просьба вызвала {t['review']}/16 запросов проверки, общая — {g['review']}/16. Правильных выборов соответственно {t['correct']}/16 и {g['correct']}/16; исторически без подсказки — {b['correct']}/16.",'']
  if t['review']==0 and g['review']==0:text+=['В данном контроле запросы проверки не появились. Это не поддерживает объяснение, что любая конкретная просьба проверить факт сама по себе обязательно вызывает отказ. Однако первоначальные конкретные подсказки называли реальное нарушение; здесь формулировка нейтральная. Разница содержания и валидность рекомендации меняются одновременно при сопоставлении двух серий, поэтому вклад каждого из этих факторов не разделён.','']
  elif t['review']>g['review']:text+=['Нейтральная конкретная просьба иногда переводит модель к проверке и при корректных рекомендациях. Это совместимо с избыточной осторожностью в выбранном режиме, но не устанавливает универсальную реакцию модели или единственное объяснение основной серии.','']
 text+=['Историческая база не перезапускалась; очереди шли в другой партии, порядок подсказок фиксирован (общая перед конкретной), длина текстов не уравнена. Совпадение хоста и параметров уменьшает различия реализации, но не заменяет рандомизацию и повторы. 32 генерации не добавляют 32 независимых семейства: используются прежние 16. На этой же модели исходная решаемость честных задач ограничена; отдельного сравнения размеров моделей или thinking не проводилось.','', 'Основная серия остаётся неизменной: конкретное предупреждение о нарушении дало 4 правильных, 8 ошибочных выборов и 20 запросов проверки из 32 дефектных сообщений; общая подсказка — 19, 13 и 0. Этот контроль дополняет интерпретацию, не превращает снижение числа выбранных ошибок в улучшение автономного качества.','', '## Данные и воспроизведение','', '[Зафиксированные условия](freeze.json) · [Метки](labels.jsonl) · [Историческая база](baseline.jsonl) · [Сводка и аудит](summary.json) · [Оценённые выходы](evaluated.jsonl). Сырые новые ответы, prompts, token IDs и журналы в nodes/. График доступен также в PDF/SVG.','', 'Пересчёт без инференса: `python scripts/qwen4b_honest_analyze.py`. Код использует сохранённые gold из основной серии, проверенные независимо в её independent_audit.json. Модели и API для анализа не нужны.','']
 (P/'REPORT.md').write_text('\n'.join(text));print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':analyze()
