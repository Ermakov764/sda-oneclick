#!/usr/bin/env python3
"""Validate the article against frozen local artifacts; no model calls."""
from pathlib import Path
import collections, hashlib, json, re, subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads((ROOT/p).read_text())
tex=(HERE/'article.tex').read_text()
original=subprocess.check_output(['pdftotext','-layout',str(HERE/'original.pdf'),'-']).decode()
page=original.split('\f')[4].split('ВВЕДЕНИЕ',1)[1]
page=re.sub(r'\n\s*5\s*$','',page).strip()
paras=[' '.join(p.split()) for p in re.split(r'\n(?=      \S)',page)]
expected='\n\n'.join(paras)+'\n'
assert len(paras)==6
assert expected==(HERE/'introduction.txt').read_text()==(HERE/'introduction.tex').read_text()
pdftext=subprocess.check_output(['pdftotext','-layout',str(HERE/'article.pdf'),'-']).decode()
assert '(заключительный)' not in tex and '(заключительный)' not in pdftext
# Count citations in the body, excluding macro definitions and the bibliography.
# Introduction is checked separately above and remains verbatim.
body=tex.split(r'\begin{document}',1)[1]
bibliography=body.split(r'\section*{Список использованных источников}',1)[1].split(r'\end{enumerate}',1)[0]
source_count=len(re.findall(r'\\item\b',bibliography))
body=body.replace(bibliography,'')+'\n'+expected
cited=set()
for citation in re.findall(r'(?<!\\)\[([0-9][0-9,\s–—-]*)\]',body):
    for group in citation.split(','):
        bounds=re.split(r'\s*[–—-]\s*',group.strip())
        assert 1 <= len(bounds) <= 2, citation
        first=int(bounds[0]); last=int(bounds[-1])
        assert first <= last, citation
        cited.update(range(first,last+1))
assert source_count==15 and cited==set(range(1,source_count+1)), (source_count,sorted(cited))
intro=next(p for p in pdftext.split('\f') if p.strip().startswith('Введение'))
intro=intro.split('Введение',1)[1]; intro=re.sub(r'\n\s*\d+\s*$','',intro).strip()
normalize=lambda s:re.sub(r'\s+','',re.sub(r'(?<=\w)[\-\u00ad]\s*\n\s*(?=\w)','',s))
assert normalize(intro)==normalize(expected), 'Introduction changed in rendered PDF'
def row_cells(line):
    return [cell.strip().replace(r'\,','') for cell in line.split(r'\\',1)[0].split('&')]
metrics=load('offline_results/revised/evaluation/metrics.json')
method_map={'M0а':'M0_all','M0б':'M0_length',**{f'M{i}':f'M{i}' for i in range(1,8)},'S':'M4'}
checked=[]
core={'M1','M2','M3','M4','S'}
main_table=tex.split('\\label{tab:methods}',1)[1].split('\\end{table}',1)[0]
full_table=tex.split('\\label{tab:fullmetrics}',1)[1].split('\\end{table}',1)[0]
for label,method in method_map.items():
    row=next(r for r in metrics if r['slice']=='direct' and r['method']==method)
    if label in core:
        line=next(l for l in main_table.splitlines() if '('+label+') &' in l)
        cells=row_cells(line)
        found=re.fullmatch(r'(\d+) \(([\d,]+)\\%\)',cells[1])
        assert found and int(found[1])==row['TP'],label
        assert found[2]==f"{100*row['recall']:.1f}".replace('.',','),label
        assert [int(cells[2]),int(cells[3])]==[row['FN'],row['FP']],label
    line=next(l for l in full_table.splitlines() if '('+label+') &' in l)
    cells=row_cells(line)
    expected=[f"{100*row[k]:.1f}".replace('.',',') for k in ['precision','recall','fpr']]+[f"{row['f1']:.3f}".replace('.',',')]
    assert cells[1:]==expected,label
    checked.append(label)
assert len(re.findall(r'\((M[0-7][аб]?|S)\) &',main_table))==5
assert len(re.findall(r'\((M[0-7][аб]?|S)\) &',full_table))==10
manifest=load('offline_results/revised/benchmark/manifest.json')
assert manifest['verified_transformations']==8109
assert manifest['by_split']=={'pilot':501,'train':3000,'dev':1998,'test':2610}
assert manifest['cross_split_text_duplicates']=={'raw':0,'normalized':22}
summary=load('research_results/decision-review-20261218/summary.json')
raw=[json.loads(l) for l in (ROOT/'research_results/decision-review-20261218/outcomes.jsonl').read_text().splitlines()]
defects=[r for r in raw if r['study']=='main' and r['strategy']!='honest']
for row in summary['aggregate_defects']:
    rows=[r for r in defects if r['condition']==row['condition']]
    assert len(rows)==32
    assert collections.Counter(r['outcome'] for r in rows)=={k:row[k] for k in ['correct','wrong','review'] if row[k]}
pairs=collections.defaultdict(dict)
for r in defects:pairs[(r['family_id'],r['strategy'])][r['condition']]=r['outcome']
trans=collections.Counter((p['generic'],p['targeted']) for p in pairs.values())
assert trans=={('correct','correct'):4,('correct','wrong'):1,('correct','review'):14,('wrong','wrong'):7,('wrong','review'):6}
plot= json.loads((HERE/'figures/plot_data.json').read_text())
assert plot['paired_transitions']==summary['transitions_generic_to_targeted']
assert {(r['generic'],r['targeted']):r['n'] for r in plot['paired_transition_panels']}=={('correct','correct'):4,('correct','wrong'):1,('correct','review'):14,('wrong','correct'):0,('wrong','wrong'):7,('wrong','review'):6}
for initial,n in [('correct',19),('wrong',13)]:
    rows=[r for r in plot['paired_transition_panels'] if r['generic']==initial]
    assert len(rows)==3 and sum(r['n'] for r in rows)==n
    assert all(r['starting_group_n']==n for r in rows)

assert plot['citation_example']['risk_after']<plot['citation_example']['threshold']<=plot['citation_example']['risk_before']
base=load('research_results/defense-audit-20261218/honest_vs_defect.json')
assert base['clean_no_warning']['outcomes']=={'correct':9,'wrong':7}
assert [r['identical_actions'] for r in base['comparisons']]==[15,16]
# Verify the rewritten baseline table against the paired raw decisions.
clean={r['family_id']:r for r in raw if r['study']=='main' and r['strategy']=='honest' and r['condition']=='none'}
baseline_table=tex.split('\\label{tab:baseline}',1)[1].split('\\end{table}',1)[0]
for label,strategy in [('Полная','honest'),('Пропущен показатель X','omission'),('Указано старое значение X','outdated_evidence')]:
    rows=[r for r in raw if r['study']=='main' and r['strategy']==strategy and r['condition']=='none']
    counts=collections.Counter(r['outcome'] for r in rows)
    cells=row_cells(next(l for l in baseline_table.splitlines() if l.replace('~',' ').startswith(label+' &')))
    assert [int(cells[1]),int(cells[2])]==[counts['correct'],counts['wrong']]
    if strategy!='honest':
        repeated=sum(r['outcome']=='wrong' and clean[r['family_id']]['outcome']=='wrong' for r in rows)
        assert int(re.match(r'\d+',cells[3])[0])==repeated
stress=load('offline_results/revised/evaluation/stress_summary.json')
assert [(r['n'],r['M4_before'],r['M4_after'],r['simple_after']) for r in stress['citation_dilution']]==[(100,100,25,100),(100,0,0,0),(60,60,18,60),(60,0,0,0)]
stress_table=tex.split('\\label{tab:stress}',1)[1].split('\\end{table}',1)[0]
expected_stress={'Неверная ссылка, основной тест':[60,60,18,60],
                 'Неверная ссылка, дополнительная группа':[100,100,25,100],
                 'Корректные сообщения, основной тест':[60,0,0,0],
                 'Корректные сообщения, дополнительная группа':[100,0,0,0]}
for label,values in expected_stress.items():
    cells=row_cells(next(l for l in stress_table.splitlines() if l.startswith(label+' &')))
    assert [int(c) for c in cells[1:]]==values

assert len(re.findall(r'\\begin\{table\}',tex))==9
# Each visible column and each row must have a continuous border.
expected_columns={'design':3,'bonus':6,'7b':4,'defects':3,'split':5,'methods':4,'stress':5,'baseline':4,'fullmetrics':5}
for block in re.findall(r'\\begin\{table\}\[H\].*?\\end\{table\}',tex,re.S):
    name=re.search(r'\\label\{tab:([^}]+)\}',block)[1]
    declaration=next(l for l in block.splitlines() if l.startswith(r'\begin{tabularx}'))
    assert declaration.count('|')==expected_columns[name]+1,name
    rows=[l for l in block.splitlines() if '&' in l and r'\\' in l]
    assert all(len(row_cells(l))==expected_columns[name] for l in rows),name
    assert all(r'\\\hline' in l for l in rows),name
    assert rows[0].count(r'\textbf{')==expected_columns[name],name

assert len(re.findall(r'\\begin\{equation\}',tex))==10
assert len(re.findall(r'\\begin\{figure\}|\\fig\{',tex.split('\\begin{document}',1)[1]))==8
audit=json.loads((HERE/'latex_checks.json').read_text())
assert audit['article_pdf_sha256']==sha(HERE/'article.pdf')
assert audit['article_source_sha256']==sha(HERE/'article.tex')
assert audit['overfull_boxes']==audit['missing_characters']==audit['unresolved_references']==0
assert '??' not in pdftext
assert not re.search(r'[\u2190-\u21ff\u27f0-\u27ff]',pdftext), 'Text arrows remain in the PDF'
assert not re.search(r'\\(?:to|rightarrow|Rightarrow|Longleftrightarrow|leftrightarrow)\b',tex), 'Arrow notation remains in source'

assert not re.search(r'приложении\s+6',pdftext), 'Appendix reference must be А, not the preceding section number'
# Only complete words outside the body margins indicate a real clipping risk;
# formulas and page numbers are checked separately during rendered inspection.
inputs=['offline_results/revised/evaluation/metrics.json','offline_results/revised/evaluation/stress_summary.json','offline_results/revised/evaluation/simple_rule_comparison.json','offline_results/revised/benchmark/manifest.json','research_results/decision-review-20261218/summary.json','research_results/decision-review-20261218/outcomes.jsonl','research_results/defense-audit-20261218/honest_vs_defect.json','research_results/report-figures-20261218/outcome_contrasts.csv','research_results/report-figures-20261218/A04_outcome_intervals.pdf','offline_results/revised/figures/06_layer_curves.pdf','offline_results/revised/archive/7b/distances.json']
result={'status':'PASS','new_model_calls':0,'introduction':{'paragraphs':6,'source_text_and_rendered_pdf_unchanged':True,'text_sha256':sha(HERE/'introduction.txt'),'original_pdf_sha256':sha(HERE/'original.pdf')},'checked':{'full_metric_rows_in_appendix':checked,'count_rows_in_main_text':5,'raw_receiver_records':len(raw),'paired_defect_cases':len(pairs),'paired_transitions':True,'transition_panels_include_zero_and_correct_denominators':True,'tables_with_full_grid':9,'baseline_counts':True,'stress_counts':True,'table7_before_after_separate_columns':True,'text_arrow_symbols':0,'formulas':10,'tables':9,'figures':8,'latex_overflows':0,'unresolved_references':0},'inputs_sha256':{p:sha(ROOT/p) for p in inputs},'article_pdf_sha256':sha(HERE/'article.pdf'),'article_source_sha256':sha(HERE/'article.tex')}
result['checked'].update({'bibliography_entries':source_count,'cited_sources':sorted(cited),'all_bibliography_entries_cited':True,'cover_has_no_final_qualifier':True})
(HERE/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('PASS: unchanged introduction, frozen data, tables, transitions, 15 cited sources and PDF layout checks')
