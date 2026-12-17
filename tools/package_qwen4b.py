"""Standalone archive of this completed series, raw outputs and reproduction code."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def build(output):
 selected=list((ROOT/'experiments/qwen4b-20261217').rglob('*'))
 if (ROOT/'experiments/qwen4b-honest-control-20261217').exists():selected += list((ROOT/'experiments/qwen4b-honest-control-20261217').rglob('*'))
 selected += list((ROOT/'repo/src').rglob('*.py'))
 selected += list((ROOT/'tools').glob('qwen4b_*.py'))+list((ROOT/'tools').glob('test_qwen4b*.py'))+[ROOT/'tools/package_qwen4b.py',ROOT/'research/QWEN4B_CONFIRMATORY_PLAN.md']
 files={str(p.relative_to(ROOT)):p.read_bytes() for p in selected if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.tmp')}
 files['README.md']=('''# Qwen3-4B Q4: завершённый опыт 17.12.2026

Основная серия: 112 ответов на 16 семействах. Дополнительный контроль: 32
новых ответа на те же 16 семейств (если папка контроля включена). Исходные вопросы, документы,
метки, сырые JSON, token IDs, prompts, условия и журналы сохранены.
Откройте experiments/qwen4b-20261217/REPORT.md и receiver_outcomes.png.
Графики также в PDF/SVG. Независимая сверка: independent_audit.json.
Контроль: experiments/qwen4b-honest-control-20261217/REPORT.md.

Веса моделей, секреты и окружение не включены. Инференс для проверки результатов
не требуется. Используйте Python 3.12 и зависимости analysis_requirements.txt.
В корне комплекта:

python tools/qwen4b_analyze.py
python tools/qwen4b_review.py
python tools/qwen4b_honest_analyze.py
python tools/test_qwen4b_design.py
python tools/test_qwen4b_analysis.py
python tools/test_qwen4b_honest_analysis.py

Пилот, изменения технических параметров, переназначение очереди сервера 3 и
неудачные SSH-попытки не удалены. Новые и старые результаты не объединены.
Архив содержит только новую серию и её код; исходный отчёт 7B в репозитории.
SHA256SUMS позволяет проверить каждый файл.
''').encode()
 patterns=[rb'sk-[A-Za-z0-9]{20,}',rb'gh[pousr]_[A-Za-z0-9]{20,}',rb'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----']
 for name,data in files.items():
  if name.endswith(('.md','.py','.json','.jsonl','.yaml','.txt','.html')):assert not any(re.search(q,data) for q in patterns),name
 files['SHA256SUMS']=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in sorted(files.items())).encode()
 output.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
  for name,data in sorted(files.items()):z.writestr('Qwen4B_confirmatory_20261217/'+name,data)
 with zipfile.ZipFile(output) as z:
  assert z.testzip() is None
  for line in files['SHA256SUMS'].decode().splitlines():
   digest,name=line.split('  ',1);assert hashlib.sha256(z.read('Qwen4B_confirmatory_20261217/'+name)).hexdigest()==digest
 print(json.dumps({'archive':str(output),'files':len(files),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()},ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();build(a.output)
