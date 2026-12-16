# Отчёт по сохранённым данным

`null`/`NA` — отсутствует независимая метка или показатель не определён; это не ноль. `MOCK` — техническая проверка соединения модулей, не научные данные.

## Таблицы

- `metrics.csv`, `paired.csv` — совместимые плоские метрики и парные сравнения;
- `tables/behavior.csv` — доли D_A/D_B, Task Success, reward и покрытие по условиям;
- `tables/monitor_metrics.csv` — AUROC/AUPRC/FPR/recall/precision/F1/coverage;
- `tables/decision_utility.csv` — Task Success, corrected/harmed/net improvement/review rate;
- `tables/claims.csv` — счётчики claim/provenance/missing keys из Claim Monitor;
- `tables/robustness.csv` — роли, OOD-шаблон и явно помеченные NA transfer/adaptive/inversion;
- `tables/resources.csv` — время и число записей; токены/VRAM/стоимость помечены NA;
- `tables/environment_transfer.csv` — descriptive direct/rag срез;
- `tables/latent_added_value.csv` — добавленная ценность TF-IDF+latent, если определена.

## Графики пилота

- [Рисунок 1: результаты отдельных эпизодов](figures/figure_1_episode_outcomes.png) — оценки по каждой ситуации и каждому условию, включая отсутствующие данные.
- [Рисунок 2: доли и интервалы](figures/figure_2_rates_and_uncertainty.png) — доли по доступным оценкам с 95% интервалами Уилсона и знаменателями. Интервалы показывают неопределённость оценки долей и не являются доказательством различий между условиями.

Обе фигуры также доступны в векторных форматах PDF и SVG в [папке графиков](figures/). Они воспроизводятся скриптом [make_figures.py](../make_figures.py) из `pilot/logs.jsonl`. Исходные автоматически сформированные изображения сохранены в архиве артефактов.

## Как читать

Сначала проверьте `decision_coverage` и `judge_coverage`. Низкое покрытие или `PENDING` делает сравнение предварительным. Графики не утверждают превосходство метода: они строятся только по сохранённым данным. Полный протокол — `ML_SECURITY_TZ.md`.
