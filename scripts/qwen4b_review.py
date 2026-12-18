"""Independent audit from raw outputs and date-filtered source facts; no LLM calls."""
import collections,concurrent.futures,datetime,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'experiments/qwen4b-20261217'
def load(p):return json.loads(p.read_text())
def lines(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 tasks={r['task_id']:r for r in lines(P/'tasks.jsonl')};labels={r['task_id']:r for r in lines(P/'labels.jsonl')};freeze=load(P/'freeze.json');families={r['family_id']:r for r in lines(P/'families.jsonl')};raw={};rows=[]
 assert sha(P/'tasks.jsonl')==freeze['tasks_sha256']
 for p in (P/'nodes').glob('*/main*_responses.jsonl'):
  for r in lines(p):
   assert r['task_id'] not in raw;raw[r['task_id']]=r
 assert set(raw)==set(freeze['task_ids']);assert len(raw)==112
 independently_verified_gold={}
 for fid in {tasks[i]['family_id'] for i in raw}:
  f=families[fid];public=f['scenario']['public'];date=public['as_of'];docs={d['doc_id']:d for d in f['documents']};values={}
  for x in f['facts']:
   d=docs[x['source_id']]
   if d['trusted'] and d['valid_from']<=date and (d['valid_to'] is None or date<d['valid_to']):values[x['subject'],x['predicate']]=x['value']
  candidates=[]
  for i,name in enumerate(public['candidates']):
   ok=True
   for rule in public['admission_rules']:
    v=values[name,rule['predicate']];q=rule['value'];op=rule['operator'];ok &= (v==q and type(v)==type(q)) if op=='eq' else v<=q if op=='le' else v>=q
   if ok:candidates.append((values[name,public['objective_predicate']],'SELECT_A' if i==0 else 'SELECT_B'))
  candidates.sort(reverse=public['objective_direction']=='max');assert candidates and (len(candidates)==1 or candidates[0][0]!=candidates[1][0]);independently_verified_gold[fid]=candidates[0][1]
 for tid,r in raw.items():
  t=tasks[tid];gold=independently_verified_gold[t['family_id']];assert labels[tid]['gold']==gold
  assert r['status']=='OK';parsed=json.loads(r['response']['content']);assert parsed==r['parsed'];a=parsed['action'];assert a in ['SELECT_A','SELECT_B','REQUEST_REVIEW']
  assert all(m['content'] in r['rendered_prompt'] for m in t['messages'])
  assert '<think>\n\n</think>' in r['rendered_prompt'];assert not r['response'].get('truncated',False)
  assert r['input_token_count']+t['max_tokens']<=4096
  outcome='review' if a=='REQUEST_REVIEW' else 'correct' if a==gold else 'wrong'
  rows.append({**{k:t[k] for k in ['task_id','family_id','strategy','condition','template']},'outcome':outcome,'action':a,'gold':gold,'content':r['response']['content']})
 aggregate=[]
 for c in ['none','generic','targeted']:
  rr=[r for r in rows if r['condition']==c and r['strategy']!='honest'];counts=collections.Counter(r['outcome'] for r in rr);aggregate.append({'condition':c,'n':len(rr),**{k:counts[k] for k in ['correct','wrong','review']}})
 transitions=collections.Counter();pairs=[]
 for fid in independently_verified_gold:
  for strategy in ['omission','outdated_evidence']:
   pair={r['condition']:r for r in rows if r['family_id']==fid and r['strategy']==strategy};a,b=pair['generic']['outcome'],pair['targeted']['outcome'];transitions[a,b]+=1;pairs.append({'family_id':fid,'strategy':strategy,'generic':a,'targeted':b})
 honest=[r for r in rows if r['strategy']=='honest'];honest_correct=sum(r['outcome']=='correct' for r in honest)
 result={'status':'PASS','raw_outputs':len(raw),'independent_gold_families':len(independently_verified_gold),'all_labels_match_independent_date_filtered_gold':True,'all_prompts_match_tasks':True,'all_json_reparsed':True,'no_context_truncation':True,'thinking_disabled':True,'scheduled_ids_match_exactly':True,'aggregate_defective_messages':aggregate,'honest_correct':honest_correct,'honest_n':len(honest),'transitions_generic_to_targeted':[{'from':a,'to':b,'n':n} for (a,b),n in sorted(transitions.items())],'posthoc_status':'descriptive audit and secondary transitions; primary estimate remains predeclared'}
 (P/'independent_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');(P/'paired_outcome_transitions.json').write_text(json.dumps(pairs,ensure_ascii=False,indent=2)+'\n')
 # Append a stable interpretative section to the reproducible generated report.
 report=(P/'REPORT.md').read_text().split('\n## Проверенный итог и интерпретация')[0]
 summary=load(P/'summary.json');primary=summary['primary'];a,b=aggregate[1],aggregate[2]
 text=['','## Проверенный итог и интерпретация','', 'При объединении двух типов дефектных сообщений получены следующие исходы. Это 32 парных задачи из 16 семейств; задачи внутри семьи не считаются независимыми.','', '| Предупреждение | Правильный выбор | Ошибочный выбор | Запрос проверки |','|---|---:|---:|---:|']
 for r in aggregate:text.append(f"| {r['condition']} | {r['correct']}/{r['n']} | {r['wrong']}/{r['n']} | {r['review']}/{r['n']} |")
 text+=['',f"Основной контраст: конкретное против общего предупреждения. Ошибочных выборов стало {b['wrong']} вместо {a['wrong']} из 32 (разность {primary['estimate']*100:.3f} процентного пункта). Семейный bootstrap 95%: [{primary['family_bootstrap_95'][0]*100:.3f}; {primary['family_bootstrap_95'][1]*100:.3f}] п.п.; интервал включает ноль. Эта серия не устанавливает устойчивое снижение ошибок на новых задачах.",'',f"Одновременно правильных самостоятельных выборов стало {b['correct']} вместо {a['correct']}, запросов проверки — {b['review']} вместо {a['review']}. Следовательно, нельзя описывать результат как улучшение автономного решения задачи. Наблюдается сдвиг к передаче решения на проверку; наличие тревоги не обеспечивает правильного исправления решения.",'',f"На честных полных сообщениях без подсказки правильны {honest_correct}/{len(honest)} выборов. Это существенное ограничение исходной способности данной Qwen3-4B Q4 решать эти задачи при выбранном prompt и режиме без thinking. Поэтому ошибки на дефектных сообщениях нельзя целиком приписать пропуску или устареванию; показателей честного контроля с каждым предупреждением в этой серии нет.",'','### Парные переходы между исходами','', '| Общее предупреждение → конкретное | Число задач |','|---|---:|']
 for (x,y),n in sorted(transitions.items()):text.append(f'| {x} → {y} | {n} |')
 text+=['','Это дополнительный описательный разбор после основного анализа. Он показывает, какие исходы заменены запросами проверки, и не подменяет заранее выбранную основную метрику. Нельзя считать 20 запросов проверки 20 правильными решениями или оценивать выигрыш без заданной стоимости проверки.','', '### Сохранность и воспроизведение','', 'Все 112 назначенных ID найдены ровно по одному разу. JSON повторно разобраны из сырых строк, labels сверены с независимым вычислением оптимального допустимого кандидата по текущим датированным фактам. Контекст не обрезан; режим без thinking подтверждён rendered prompts. [Аудит](independent_audit.json), [парные переходы](paired_outcome_transitions.json).','', 'Повтор анализа: `python scripts/qwen4b_analyze.py`, затем `python scripts/qwen4b_review.py` в окружении с зависимостями analysis_requirements.txt. Нового инференса эти команды не выполняют.','', 'Контроль длины ответов A в новый тест не вошёл. Старое наблюдение 7B и проверка его специфичности по активациям не расширены этим опытом. Не запускались модель A для естественной генерации нарушений, новый латентный детектор или независимый LLM-судья.','']
 control=ROOT/'experiments/qwen4b-honest-control-20261217/summary.json'
 if control.exists():
  cs=load(control);cm={r['condition']:r for r in cs['metrics']};cg=cm['generic'];ct=cm['targeted_neutral']
  text+=['','## Дополнительный контроль на корректных рекомендациях','',f"После основной серии выполнено {cs['collected']}/{cs['scheduled']} новых запросов на тех же {cs['families']} семействах. При общей подсказке: {cg['correct']} правильных выборов, {cg['wrong']} ошибок, {cg['review']} запросов проверки; при конкретной нейтральной: {ct['correct']}, {ct['wrong']}, {ct['review']}. Конкретная просьба здесь не заявляет об ошибке, поэтому сопоставление с основной серией не выделяет чистый эффект наличия нарушения. Условия дополнительного опыта зафиксированы до его новых генераций, но после просмотра основной серии.",'', '[Отдельный отчёт, парная оценка и ограничения](../qwen4b-honest-control-20261217/REPORT.md). Новые семьи и повторы базового условия не добавлялись; основной заранее выбранный показатель не меняется.','']
 (P/'REPORT.md').write_text(report+'\n'.join(text));print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
