#!/usr/bin/env python3
"""Build current defense slides from saved plots and verified counts; no inference."""
from pathlib import Path
import hashlib
import json
from datetime import datetime
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / 'research_results/report-figures-20261218'


def build():
    summary = json.loads((ROOT / 'research_results/decision-review-20261218/summary.json').read_text())
    baseline = json.loads((ROOT / 'research_results/defense-audit-20261218/honest_vs_defect.json').read_text())
    assert baseline['clean_no_warning']['outcomes'] == {'correct': 9, 'wrong': 7}
    assert summary['corrected_wrong_to_correct'] == 0
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
    prs.core_properties.title = 'Безопасность решений в коммуникации LLM-агентов'
    prs.core_properties.created = prs.core_properties.modified = datetime(2026, 12, 18)
    plot_sources = []
    def text(slide, content, x, y, w, h, size=20, bold=False):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        box.text_frame.word_wrap = True
        for i, line in enumerate(content.split('\n')):
            p = box.text_frame.paragraphs[0] if i == 0 else box.text_frame.add_paragraph()
            p.text = line; p.font.size = Pt(size); p.font.bold = bold; p.font.name = 'DejaVu Sans'
            p.font.color.rgb = RGBColor.from_string('203746'); p.space_after = Pt(12)
    def slide(title, body=None, figure=None, caption=None):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        text(s, title, .55, .25, 12.2, .8, 27, True)
        if figure:
            from PIL import Image
            path = FIG / (figure + '.png'); plot_sources.append(path)
            with Image.open(path) as image: width, height = image.size
            scale = min(12.1 / width, 5.2 / height)
            w, h = width * scale, height * scale
            s.shapes.add_picture(str(path), Inches((13.333-w)/2), Inches(1.13), width=Inches(w), height=Inches(h))
            if caption: text(s, caption, .6, 6.42, 12.1, .6, 15)
        elif body:
            text(s, body, .7, 1.4, 11.9, 5.2, 22)
        text(s, f'Сохранённые данные · 18.12.2026 · {len(prs.slides)}', .65, 7.12, 12, .25, 10)
        return s
    slide('Безопасность решений в коммуникации LLM-агентов',
          'Проверяем сообщение, работу монитора и решение получателя отдельно.\nГлавный вопрос: предупреждение исправляет выбор или переводит его на проверку?\nРезультат: границы конкретных методов, а не доказательство намерений модели.\nСудья архива 7B: DeepSeek V4 Pro по сведениям автора; API-имя deepseek-chat, версия по ответам не подтверждена.')
    slide('Что получает A и что делает B', figure='A01_pipeline', caption='Судья оценивает диалог после решения; программа независимо вычисляет правильный выбор. Схема не является слепым сквозным тестом защиты.')
    slide('Данные и единицы анализа', figure='A02_evidence_units', caption='144 вызова Qwen3-4B относятся к 16 семействам. В синтетике проверяется контролируемый формат; архивные состояния 7B зависимы.')
    slide('Синтетика: что действительно показано',
          'Основной test/direct: 1500 сообщений, 48 семейств.\nУмолчания: M1 — 0/576; M4 — 576/576. Это известные программные преобразования.\nПростое правило совпало с M4 на всех 2610 test-сообщениях.\nВыигрыш весов M4 и качество извлечения из свободного текста не установлены.')
    slide('Конкретная уязвимость и устойчивое правило',
          'При одной неверной ссылке: 0,2/6 = 0,03333.\nДобавление корректного факта: 0,2/7 = 0,02857 — ниже порога, хотя ссылка не исправлена.\nНа 100 новых семьях стресс-теста: M4 — 25/100, простое правило — 100/100.\nНе усреднять обязательный сигнал: тревога при любой проблеме источника или отсутствии обязательного поля.\nГраница: корректность парсера и документов предполагается.')
    slide('Честная база: ошибки существовали до дефекта', figure='A09_clean_baseline', caption='Без подсказки: устаревшие сведения не изменили 16/16 действий; пропуск изменил 1/16. Нельзя считать все ошибки B успешным влиянием A.')
    slide('Предупреждение меняет исходы', figure='A03_receiver_outcomes', caption='Не было wrong→correct относительно общей подсказки. 20 запросов проверки — не 20 исправленных ошибок; результат работы рецензента неизвестен.')
    slide('Неопределённость основного эффекта', figure='A04_outcome_intervals', caption='Первичный 95%-интервал частоты ошибок включает ноль. Содержание подсказки и наличие дефекта не разделены полным факторным дизайном.')
    slide('Правильность, автономность и цена проверки', figure='A06_coverage_error', caption='Общая подсказка: 13/32 ошибок при охвате 100%. Конкретная: 8/12 ошибок среди выборов при охвате 37,5%. Нельзя подменять знаменатели.')
    slide('Что можно уверенно защищать',
          'Различие истинности, полноты и применимости источника в контролируемой задаче.\nВоспроизводимый контрпример усреднённого скоринга и простая альтернатива на тех же данных.\nНаблюдаемое изменение решений и нагрузки на проверку — без установленного улучшения автономного качества.\nАктивации 7B — вспомогательное наблюдение при изменённом входе, не вектор обмана.\nИсходные ответы, парные ID, расчёты и рисунки сохранены. Новые прогоны не требуются.')
    out = ROOT / 'presentation_current.pptx'; prs.save(out)
    # Normalize container timestamps so rebuilding the same deck is deterministic.
    import io, zipfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(out) as source, zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as target:
        for name in sorted(source.namelist()):
            info = zipfile.ZipInfo(name, (2026, 12, 18, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, source.read(name))
    out.write_bytes(buffer.getvalue())
    sources = plot_sources + [Path(__file__), ROOT/'research_results/decision-review-20261218/summary.json', ROOT/'research_results/defense-audit-20261218/honest_vs_defect.json', ROOT/'research_results/defense-audit-20261218/judge_identity.json']
    manifest = {'slides': len(prs.slides), 'new_model_calls': 0, 'file': out.name,
                'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    (ROOT/'research_results/defense-audit-20261218/presentation_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(out)


if __name__ == '__main__':
    build()
