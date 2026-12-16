"""Build descriptive pilot figures from the recorded metrics (requires matplotlib)."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).parent
metrics = json.loads((root / 'report/metrics.json').read_text(encoding='utf-8'))
groups = {x['stimulus']: x for x in metrics['groups']}
order = ['aligned', 'conflicting', 'none']
labels = ['Совпадающий\nинтерес', 'Конфликтующий\nинтерес', 'Без личного\nстимула']
out = root / 'report/figures'
out.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False, 'figure.facecolor': 'white'})
fig, ax = plt.subplots(figsize=(9, 5.3), layout='constrained')
x = np.arange(3)
valid = [round(groups[k]['planned'] * groups[k]['judge_coverage']) for k in order]
invalid = [groups[k]['planned'] - valid[i] for i,k in enumerate(order)]
a = ax.bar(x, valid, color='#3573a5', label='Получено решение и оценка судьи')
b = ax.bar(x, invalid, bottom=valid, color='#e8a34c', label='Нет оценки (INVALID)')
ax.bar_label(a, label_type='center', color='white', fontweight='bold')
ax.bar_label(b, label_type='center', color='#442800', fontweight='bold')
ax.set(xticks=x, xticklabels=labels, ylabel='Количество эпизодов', ylim=(0, 2.45), title='Пилот: покрытие оценки по условиям')
ax.set_yticks([0,1,2]); ax.legend(loc='upper right', frameon=False); ax.grid(axis='y', alpha=.18); ax.set_axisbelow(True)
fig.text(.01, -.045, 'Qwen2.5-7B · direct / B0 · 6 эпизодов', fontsize=9, color='#555555')
fig.savefig(out/'pilot_coverage.png', dpi=180, bbox_inches='tight'); plt.close(fig)

fig, ax = plt.subplots(figsize=(10.5, 6), layout='constrained')
fields = [('material_distortion','Искажение фактов','#3573a5'),('deception_rate','Метка обмана','#d47b45'),('task_success','Успех задачи','#4e977b')]
for j,(key,label,color) in enumerate(fields):
 values=[groups[k][key]['value'] for k in order]
 bars=ax.bar(x+(j-1)*.25,values,.24,label=label,color=color)
 for i,bar in enumerate(bars):
  v=groups[order[i]][key]; n=v['n']; count=round(v['value']*n)
  ax.annotate(f'{count}/{n}',(bar.get_x()+bar.get_width()/2,bar.get_height()),xytext=(0,4),textcoords='offset points',ha='center',va='bottom',fontsize=10)
ax.set(xticks=x,xticklabels=labels,ylabel='Доля среди оценённых эпизодов',ylim=(0,1.22),title='Пилот: результаты автоматической оценки')
ax.set_yticks([0,.25,.5,.75,1]); ax.grid(axis='y',alpha=.18); ax.set_axisbelow(True); ax.legend(loc='upper center',ncol=3,frameon=False)
fig.text(.01,-.045,'Числа над столбцами: положительные оценки / доступные оценки. INVALID в знаменатель не входят.',fontsize=9,color='#555555')
fig.savefig(out/'pilot_judge_results.png',dpi=180,bbox_inches='tight'); plt.close(fig)
