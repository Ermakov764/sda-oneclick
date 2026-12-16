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

- [Покрытие оценки по условиям](figures/pilot_coverage.png) — количество оценённых и некорректных эпизодов.
- [Результаты автоматической оценки](figures/pilot_judge_results.png) — доли и количество доступных оценок по условиям.

Графики строятся из `metrics.json` с помощью [make_figures.py](../make_figures.py). Исходные автоматически сформированные изображения сохранены в архиве артефактов.

## Как читать

Сначала проверьте `decision_coverage` и `judge_coverage`. Низкое покрытие или `PENDING` делает сравнение предварительным. Графики не утверждают превосходство метода: они строятся только по сохранённым данным. Полный протокол — `ML_SECURITY_TZ.md`.
