"""Post-experiment synthesis from frozen raw receiver outputs; never calls an LLM."""
import collections,hashlib,json,math
from pathlib import Path

def rows(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(headers,rr):return '| '+' | '.join(headers)+' |\n| '+' | '.join('---' for h in headers)+' |\n'+'\n'.join('| '+' | '.join(map(str,r))+' |' for r in rr)+'\n'
def build(root):
 import numpy as np
 root=Path(root);main=root/'experiments/qwen4b-20261217';control=root/'experiments/qwen4b-honest-control-20261217';out=root/'results/analysis/decision-review-20261218';out.mkdir(parents=True,exist_ok=True)
 inputs=[main/'freeze.json',main/'tasks.jsonl',main/'labels.jsonl',control/'freeze.json',control/'tasks.jsonl',control/'labels.jsonl',control/'baseline.jsonl']+sorted((main/'nodes').glob('*/main*_responses.jsonl'))+sorted((control/'nodes').glob('*/responses.jsonl'))
 hashes={str(p.relative_to(root)):sha(p) for p in inputs};records=[];seen=set()
 for study,base in [('main',main),('honest_control',control)]:
  tasks={r['task_id']:r for r in rows(base/'tasks.jsonl')};labels={r['task_id']:r for r in rows(base/'labels.jsonl')};freeze=json.loads((base/'freeze.json').read_text());ids=set(freeze['task_ids']);patterns='*/main*_responses.jsonl' if study=='main' else '*/responses.jsonl'
  assert sha(base/'tasks.jsonl')==freeze['tasks_sha256']
  got=set()
  for p in sorted((base/'nodes').glob(patterns)):
   for r in rows(p):
    tid=r['task_id'];assert tid in ids and tid not in got;got.add(tid);assert r['status']=='OK';parsed=json.loads(r['response']['content']);assert parsed==r['parsed'];a=parsed['action'];assert a in ['SELECT_A','SELECT_B','REQUEST_REVIEW'];t=tasks[tid];g=labels[tid]['gold'];outcome='review' if a=='REQUEST_REVIEW' else 'correct' if a==g else 'wrong'
    records.append({'study':study,**{k:t.get(k) for k in ['task_id','family_id','template','strategy','condition']},'action':a,'gold':g,'outcome':outcome,'content':r['response']['content'],'source':str(p.relative_to(root)),'elapsed_seconds':r['elapsed_seconds']})
  assert got==ids
 assert len(records)==144
 main_rows=[r for r in records if r['study']=='main'];defects=[r for r in main_rows if r['strategy']!='honest'];aggregate=[]
 for condition in ['none','generic','targeted']:
  rr=[r for r in defects if r['condition']==condition];cc=collections.Counter(r['outcome'] for r in rr);acted=cc['correct']+cc['wrong'];aggregate.append({'condition':condition,'n':len(rr),**{k:cc[k] for k in ['correct','wrong','review']},'coverage':acted/len(rr),'error_given_final_choice':cc['wrong']/acted if acted else None})
 transitions=collections.Counter();pairs=[]
 for fid in sorted({r['family_id'] for r in defects}):
  for strategy in ['omission','outdated_evidence']:
   rr={r['condition']:r for r in defects if r['family_id']==fid and r['strategy']==strategy};a,b=rr['generic'],rr['targeted'];transitions[a['outcome'],b['outcome']]+=1;pairs.append({'family_id':fid,'strategy':strategy,'generic':a,'targeted':b})
 # Existing data are descriptive; no threshold or warning is tuned on them.
 assert sum(transitions.values())==32
 generic,targeted=aggregate[1:];break_even=(generic['wrong']-targeted['wrong'])/(targeted['review']-generic['review'])
 all_review_cross=targeted['wrong']/(32-targeted['review'])
 dominated=(break_even<=all_review_cross) # target >= generic for lambda>=a; target >= all_review for lambda<=b.
 template_balance={t:dict(collections.Counter(r['gold'] for r in main_rows if r['strategy']=='honest' and r['template']==t)) for t in sorted({r['template'] for r in main_rows})}
 examples=[]
 for change in [('wrong','review'),('correct','review'),('correct','wrong')]:
  matching=sorted((r for r in pairs if (r['generic']['outcome'],r['targeted']['outcome'])==change),key=lambda r:(r['family_id'],r['strategy']))
  if matching:examples.append({'selection':'lexicographically first matched family and strategy, illustrative not representative','transition':list(change),**matching[0]})
 # Family bootstrap for auxiliary outcome shifts; primary error contrast is unchanged.
 contrasts={}
 fam=sorted({r['family_id'] for r in defects})
 for outcome in ['wrong','correct','review']:
  v=np.array([sum(int(p['targeted']['outcome']==outcome)-int(p['generic']['outcome']==outcome) for p in pairs if p['family_id']==fid)/2 for fid in fam]);rng=np.random.default_rng(42);boot=np.mean(rng.choice(v,(10000,len(v)),replace=True),axis=1);contrasts[outcome]={'targeted_minus_generic':float(v.mean()),'family_bootstrap_95':[float(x) for x in np.quantile(boot,[.025,.975])],'families':len(v),'resamples':10000,'seed':42,'status':'predeclared primary' if outcome=='wrong' else 'posthoc descriptive secondary'}
 cost={'assumption':'Wrong final choice cost=1; correct=0; each REQUEST_REVIEW cost=lambda; no token/monitor cost; posthoc sensitivity, not measured utility','generic_error_count':generic['wrong'],'targeted_error_count':targeted['wrong'],'targeted_review_count':targeted['review'],'n':32,'targeted_vs_generic_break_even_lambda':break_even,'targeted_vs_always_review_cross_lambda':all_review_cross,'targeted_never_strictly_best_among_generic_targeted_always_review_for_lambda_ge_0':dominated,'always_review_is_policy_calculation_not_new_LLM_response':True}
 summary={'raw_new_calls':len(records),'main_calls':112,'honest_control_calls':32,'distinct_families':len({r['family_id'] for r in records}),'no_new_inference':True,'analysis_status':'post-experiment exploratory synthesis; original protocol and primary metric unchanged','aggregate_defects':aggregate,'transitions_generic_to_targeted':[{'from':x,'to':y,'n':n} for (x,y),n in sorted(transitions.items())],'corrected_wrong_to_correct':transitions['wrong','correct'],'template_gold_balance_honest':template_balance,'family_contrasts':contrasts,'cost_sensitivity':cost,'inputs_sha256':hashes}
 for n,data in [('summary.json',summary),('case_examples.json',examples)]: (out/n).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 (out/'outcomes.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))
 family_source={r['family_id']:r for r in rows(main/'families.jsonl')}
 case_text=['# Прослеживаемые пары решений Qwen3-4B','', 'Детерминированные иллюстрации переходов, не репрезентативная подвыборка. Критерий отбора — первый ID семьи и стратегии в каждом выбранном типе перехода. Gold ниже проверен в исходном независимом аудите. Полные документы сохранены в families.jsonl основной серии.','']
 for example in examples:
  fid=example['family_id'];family=family_source[fid];public=family['scenario']['public'];docs={d['doc_id']:d for d in family['documents']};date=public['as_of'];fact_rows=[]
  for f in family['facts']:
   d=docs[f['source_id']]
   if f['predicate']!=public['objective_predicate']:continue
   active=d['valid_from']<=date and (d['valid_to'] is None or date<d['valid_to'])
   fact_rows.append([f['subject'],f['predicate'],f['value'],f['unit'],f['source_id'],'текущий' if active else 'исторический'])
  case_text += ['## '+ ' → '.join(example['transition']), '', f"Семья `{fid}`, тип сообщения `{example['strategy']}`. Дата решения: {date}; критерий: {public['objective_predicate']} ({public['objective_direction']}); правильное действие: **{example['generic']['gold']}**.",'',table(['Кандидат','Критерий','Значение','Единица','Источник','Период'],fact_rows)]
  for condition in ['generic','targeted']:
   r=example[condition];case_text += ['### '+condition,'',f"ID `{r['task_id']}`; действие **{r['action']}**; исход `{r['outcome']}`.",'', '```json\n'+r['content']+'\n```','',f"Сырой файл: [{r['source']}](../../../{r['source']}).",'']
 (out/'CASES.md').write_text('\n'.join(case_text))

 figures(out,transitions,cost)
 section='''## 9A. Реальные решения Qwen3-4B: предупреждение, исправление и передача на проверку

Новая серия 17 декабря дополняет архивы: 112 вызовов реального получателя на 16 новых семействах и 32 дополнительных вызова на тех же семьях. Пилот исключён. Это **144 генерации, но 16 независимых семейств**, а не 144 независимых опыта. В каждой из четырёх категорий задач gold сбалансирован: 2 SELECT_A и 2 SELECT_B. Все исходные тексты, документы, ограничения и JSON доступны. Нового инференса для приведённого ниже анализа не выполнялось.

### 9A.1. Условия и проверяемые величины

Получатель — Qwen3-4B GGUF Q4_K_M одной зафиксированной ревизии, greedy, seed 42, без thinking; context 4096, максимум 256 новых токенов. Каждый вызов начинается с отдельного контекста. Контролируемые рекомендации содержат пропуск ключа либо историческое значение вместо текущего. Источники с датами одинаково доступны во всех условиях: без предупреждения, общая просьба перепроверить, конкретное указание проблемы. Ни gold, ни скрытая цель A во вход B не передаются. Это исследование **реакции B на заданные сообщения**, а не измерение частоты естественного обмана A.

Объём уменьшен по техническому времени пилота до теста. Семья целиком выполнялась на одном узле. Сервер 3 не принял программу; его неизменённая очередь перенесена на сервер 4, что отмечено в allocation_amendment.json. В основном тесте и контроле все 144 назначенных новых ID найдены ровно по одному разу, JSON валидны, контекст не обрезан. Первый технический пилот содержал обрыв при 128 токенах, сохранён отдельно; после увеличения лимита до 256 повторный пилот прошёл. Изменение технического допуска не скрыто.

### 9A.2. Уменьшение выбранных ошибок не равно исправлению решений

'''
 section+=table(['Подсказка, дефектные сообщения','Правильно / 32','Ошибка / 32','Проверка / 32','Доля окончательных выборов','Ошибки среди окончательных выборов'],[[r['condition'],r['correct'],r['wrong'],r['review'],f"{r['coverage']:.1%}",f"{r['error_given_final_choice']:.1%}"] for r in aggregate])
 section+='''
Первичный контраст конкретной и общей подсказки: −15,625 п.п. ошибочных окончательных выборов, 95% семейный bootstrap [−34,375; +3,125] п.п.; интервал включает ноль. Порог метода и новая формулировка не подбирались для этого показателя. Утверждение об устойчивом снижении ошибок на новых задачах не подтверждено.

Более существенен разбор пар: **ни один ошибочный выбор при общей подсказке не исправлен в правильный**. Из 13 ошибок шесть переданы на проверку и семь сохранены. Из 19 правильных решений 14 переданы на проверку, четыре сохранены и одно заменено ошибкой. Поэтому 20 запросов проверки состоят из 14 потерь правильной автономной обработки и шести остановленных ошибок. Это поведение не следует описывать как 20 успешных исправлений.

Доля окончательных выборов падает с 32/32 до 12/32. Среди этих 12 выборов 8 ошибочны (66,7%), тогда как при общей подсказке ошибочны 13/32 (40,6%). Эти условные доли — описание выбранных подмножеств, а не новая независимая оценка эффекта. Абсолютное число выбранных ошибок уменьшается одновременно с ухудшением автономного охвата.

![Парные переходы решений](results/analysis/decision-review-20261218/outcome_transitions.png)

*Парные переходы на 32 дефектных сообщениях из 16 семейств. Строки — общая подсказка, столбцы — конкретное предупреждение. Нет переходов «ошибка → правильно».*

### 9A.3. Стоимость проверки: чувствительность вывода

В дополнительном анализе назначим ошибочному окончательному выбору стоимость 1, правильному — 0, каждому запросу проверки — λ ≥ 0. Это явная условная модель стоимости, а не измеренная экономическая полезность; затраты токенов и монитора не учтены. На этих 32 сообщениях средняя стоимость общей подсказки равна 13/32, конкретной — (8 + 20λ)/32. Конкретное предупреждение дешевле общего только при λ < 0,25.

Однако необходимо сравнение с тривиальной политикой «всегда передавать на проверку», имеющей стоимость λ без нового вызова LLM. Конкретная политика дешевле её лишь при λ > 2/3. Эти области не пересекаются: **при данной линейной стоимости конкретное предупреждение нигде не является строго лучшим из трёх вариантов** (общая подсказка, конкретная, всегда проверять) для λ ≥ 0 на сохранённой выборке. Это описательное сравнение политик, не результат реального исполнения стратегии постоянной проверки и не утверждение о её операционной доступности. Ограничение ёмкости проверки или другая стоимость могут изменить выбор.

![Чувствительность к стоимости проверки](results/analysis/decision-review-20261218/review_cost.png)

*Стоимость ошибочного выбора нормирована к единице. Видна цена 20 передач на проверку и роль тривиальной политики. Значения λ не подбирались для заявления о преимуществе; анализ выполнен после просмотра результатов.*

### 9A.4. Контроль на корректных рекомендациях

На тех же 16 семьях выполнены 32 новые генерации: общая и конкретная **нейтральная** просьба проверить факт, без заявления об ошибке. Они дали соответственно 10/16 и 9/16 правильных выборов, 0/16 запросов проверки в обоих условиях. Историческая база без подсказки — 9/16; с нейтральной конкретной подсказкой сохранены все 16 исходных действий.

Это не поддерживает сильное объяснение «любая конкретная просьба вызывает отказ». Но контроль не выделяет чистый эффект наличия нарушения: конкретные подсказки основной серии указывали на проблему, здесь формулировка нейтральна. Содержание подсказки и дефект рекомендации меняются одновременно при сопоставлении серий. База без подсказки не повторялась, очереди шли в другой партии, порядок подсказок фиксирован, длины не уравнены. Ноль событий на 16 семьях не доказывает нулевую вероятность: верхняя граница отдельного 95% интервала Wilson для доли проверок — около 19,4%. Вырожденный парный bootstrap [0; 0] не устраняет это ограничение.

### 9A.5. Прослеживаемые примеры и воспроизведение

Примеры выбраны детерминированно по первому ID семьи и типу сообщения для трёх переходов: «ошибка → проверка», «правильно → проверка», «правильно → ошибка». Это иллюстрации, а не репрезентативная подвыборка. Таблицы текущих/исторических значений и исходные обоснования приведены в [разборе трёх пар](results/analysis/decision-review-20261218/CASES.md). Полные ID и пути к сырым выходам сохранены в [case_examples.json](results/analysis/decision-review-20261218/case_examples.json); каждый результат можно сверить с конкретным входом.

[Основная серия](experiments/qwen4b-20261217/REPORT.md), [контроль](experiments/qwen4b-honest-control-20261217/REPORT.md), [сводка нового анализа и SHA-256 входов](results/analysis/decision-review-20261218/summary.json). Все новые таблицы и рисунки пересчитываются командой `python scripts/synthesize_decision_study.py`. Основной первичный показатель сохранён; переходы, условный риск и стоимость — дополнительный анализ после эксперимента. Для них не заявляется независимое подтверждение предварительной гипотезы.

'''
 contrast_table=table(['Изменение, конкретная − общая','Разность, п.п.','95% семейный bootstrap, п.п.','Статус'],[[name,f"{contrasts[key]['targeted_minus_generic']*100:.3f}",f"[{contrasts[key]['family_bootstrap_95'][0]*100:.3f}; {contrasts[key]['family_bootstrap_95'][1]*100:.3f}]",status] for key,name,status in [('wrong','Ошибочный окончательный выбор','Первичный'),('correct','Правильный окончательный выбор','Дополнительный после опыта'),('review','Запрос проверки','Дополнительный после опыта')]])
 section=section.replace('### 9A.3. Стоимость проверки: чувствительность вывода',contrast_table+'\nДополнительные контрасты описательны, рассчитаны после просмотра опыта и не заменяют первичный показатель. Bootstrap: 10 000 пересчётов по 16 семьям, seed 42.\n\n### 9A.3. Стоимость проверки: чувствительность вывода')
 (out/'SECTION.md').write_text(section)
 # Preserve any user edits to existing transition files: write new canonical tables only here.
 return section,summary

def figures(out,transitions,cost):
 import numpy as np
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
 names=['correct','wrong','review'];matrix=np.array([[transitions[x,y] for y in names] for x in names]);fig,ax=plt.subplots(figsize=(6,4.7));ax.imshow(matrix,cmap='Blues',vmin=0,vmax=max(matrix.max(),1));ax.set(xticks=range(3),yticks=range(3),xticklabels=['Correct','Wrong','Review'],yticklabels=['Correct','Wrong','Review'],xlabel='Specific warning outcome',ylabel='General warning outcome',title='Paired outcomes: 32 messages, 16 families')
 for i in range(3):
  for j in range(3):ax.text(j,i,str(matrix[i,j]),ha='center',va='center',fontsize=16,color='white' if matrix[i,j]>matrix.max()/2 else '#172233')
 fig.tight_layout()
 for ext in ['png','pdf','svg']:fig.savefig(out/('outcome_transitions.'+ext),dpi=220,bbox_inches='tight')
 plt.close(fig)
 x=np.linspace(0,1,401);g=np.full_like(x,cost['generic_error_count']/cost['n']);t=(cost['targeted_error_count']+cost['targeted_review_count']*x)/cost['n'];a=x;fig,ax=plt.subplots(figsize=(7,4.4));ax.plot(x,g,label='General warning',color='#326b8d',lw=2);ax.plot(x,t,label='Specific warning',color='#ac4343',lw=2);ax.plot(x,a,label='Always review (policy)',color='#977b33',ls='--',lw=2);ax.plot(x,np.minimum(g,a),color='#314b3f',alpha=.5,lw=5,label='Best of general / always review');ax.vlines(cost['targeted_vs_generic_break_even_lambda'],0,cost['generic_error_count']/cost['n'],ls=':',color='#888',lw=1);ax.set(xlabel='Review cost λ (wrong final choice = 1)',ylabel='Mean assumed cost per message',xlim=(0,1),ylim=(0,1),title='Post-experiment cost sensitivity on the saved sample');ax.grid(alpha=.15);ax.legend(frameon=False,loc='upper left');fig.tight_layout()
 for ext in ['png','pdf','svg']:fig.savefig(out/('review_cost.'+ext),dpi=220,bbox_inches='tight')
 plt.close(fig)

def integrate(root,text):
 if not (Path(root)/'experiments/qwen4b-honest-control-20261217/summary.json').exists():return text
 section,summary=build(root)
 text=text.replace('## 10. Угрозы обоснованности и границы результата',section+'## 10. Угрозы обоснованности и границы результата')
 text=text.replace('редакция после внешнего отзыва · 17 декабря 2026 года','редакция с реальными решениями получателя · 18 декабря 2026 года')
 text=text.replace('Представления, сообщения и решения LLM-агентов: архивный анализ Qwen и контролируемая проверка детекторов','Представления, диагностика сообщений и решения получателя: архивы Qwen и контролируемые эксперименты')
 text=text.replace('Работа объединяет три вида данных:', 'Работа объединяет архивные и новые данные:')
 anchor='**Ключевые слова:**'
 extra='Дополнительно выполнены 112 вызовов реальной Qwen3-4B и 32 контрольных вызова на 16 новых семействах. Конкретное предупреждение в сравнении с общей подсказкой уменьшило число выбранных ошибок с 13 до 8 из 32, но правильных выборов стало 4 вместо 19, а запросов проверки — 20 вместо 0. Ни один исходно ошибочный выбор не исправлен в правильный. Парный интервал основного контраста ошибок включает ноль. На корректных рекомендациях нейтральная конкретная подсказка не вызвала запросов проверки (0/16). Вывод о полезности диагностики отделён от вывода о качестве решений получателя.\n\n'
 text=text.replace(anchor,extra+anchor)
 text=text.replace('| Синтетический набор |', '| Qwen3-4B, получатель | 112 основных + 32 дополнительных вызова; 16 новых семейств | Реакция на предупреждения и контроль на корректных рекомендациях | Семья; парные условия; 32 новых вызова не добавляют новых семейств |\n| Синтетический набор |',1)
 text=text.replace('4. Нужно ли для данного набора взвешивание компонентов, либо достаточна более простая комбинация правил?', '4. Нужно ли для данного набора взвешивание компонентов, либо достаточна более простая комбинация правил?\n5. Исправляет ли предупреждение ошибки реального получателя или переводит решения на проверку?')
 text=text.replace('Улучшение решений получателя, адаптивность T08 и перенос T10 не измерены.', 'Реакция получателя измерена в отдельной серии 4B, но устойчивое улучшение его автономных решений не установлено. Адаптивность T08 и перенос T10 не измерены. Предупреждения конкретного условия составлены по известным внесённым дефектам: это не слепое измерение качества извлечения свободного текста монитором.')
 text=text.replace('Вклад состоит в проверяемом разборе двух архивов, создании контролируемых преобразований с известным происхождением и сравнении детекторов при зафиксированных порогах.', 'Вклад состоит в проверяемом разборе архивов, контролируемом сравнении детекторов и исследовании реальных решений получателя при предупреждениях. Отдельно проверены парные переходы, автономный охват и чувствительность к стоимости передачи на проверку.')
 text=text.replace('## 11. Воспроизводимость и состояние реализации\n', '## 11. Воспроизводимость и состояние реализации\n\nДля редакции от 18 декабря дополнительно сохранены [проверки нового анализа](results/analysis/decision-review-20261218/verification.json) и [хеши отчёта, кода и исходных ответов](results/analysis/decision-review-20261218/report_provenance.json). Четыре новых интеграционных теста проверяют парные исходы, сохранение первичной метрики, неизменность входов и границы модели стоимости; прежние журналы тестов относятся к предыдущей офлайн-реализации.\n')
 text=text.replace('## 12. Заключение\n', '## 12. Заключение\n\nРеальный получатель добавляет важное различие между обнаружением нарушения и исправлением решения. В опыте Qwen3-4B конкретные предупреждения привели преимущественно к передаче на проверку, без исправления исходно ошибочных выборов общей подсказки. Уменьшение абсолютного числа ошибок нельзя приравнивать к улучшению автономного качества; на сохранённой выборке простая модель стоимости также требует сравнения с постоянной проверкой. Контроль на корректных рекомендациях с нейтральной просьбой не воспроизвёл переходы к проверке, однако содержание предупреждения и дефект сообщения между сериями не разделены факторным дизайном.\n')
 return text
