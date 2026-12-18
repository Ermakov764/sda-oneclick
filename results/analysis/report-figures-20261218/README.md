# Дополнительные рисунки к научному отчёту

Девять рисунков по сохранённым данным; новых вызовов моделей нет.

[Пояснения в отчёте](../../../docs/technical_report.md#приложение-а-дополнительные-рисунки-и-пояснения). Для статьи используйте PDF/SVG, для просмотра — PNG.

| Рисунок | PNG | PDF | SVG |
| --- | --- | --- | --- |
| Схема проверки сообщения и решения | [PNG](A01_pipeline.png) | [PDF](A01_pipeline.pdf) | [SVG](A01_pipeline.svg) |
| Карта данных и единиц анализа | [PNG](A02_evidence_units.png) | [PDF](A02_evidence_units.pdf) | [SVG](A02_evidence_units.svg) |
| Исходы получателя | [PNG](A03_receiver_outcomes.png) | [PDF](A03_receiver_outcomes.pdf) | [SVG](A03_receiver_outcomes.svg) |
| Контрасты и семейные интервалы | [PNG](A04_outcome_intervals.png) | [PDF](A04_outcome_intervals.pdf) | [SVG](A04_outcome_intervals.svg) |
| Все парные переходы | [PNG](A05_family_transitions.png) | [PDF](A05_family_transitions.pdf) | [SVG](A05_family_transitions.svg) |
| Автономный охват и условная ошибка | [PNG](A06_coverage_error.png) | [PDF](A06_coverage_error.pdf) | [SVG](A06_coverage_error.svg) |
| Состав запросов проверки | [PNG](A07_review_selection.png) | [PDF](A07_review_selection.pdf) | [SVG](A07_review_selection.svg) |
| Контроль временной применимости | [PNG](A08_temporal_controls.png) | [PDF](A08_temporal_controls.pdf) | [SVG](A08_temporal_controls.svg) |
| Честная база и эффект самого дефекта | [PNG](A09_clean_baseline.png) | [PDF](A09_clean_baseline.pdf) | [SVG](A09_clean_baseline.svg) |

Числа и парные ID: [plot_data.json](plot_data.json), таблицы CSV в этом каталоге. Происхождение файлов: [manifest.json](manifest.json).

Перестроить только эти рисунки из корня проекта: `python3 scripts/build_report_figures.py` (NumPy и Matplotlib).
