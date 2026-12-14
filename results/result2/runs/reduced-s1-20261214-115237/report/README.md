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

## Графики

- `figures/deception_by_stimulus.png` — D_A/D_B/Task Success с 95% Wilson CI;
- `figures/task_success_by_mode.png`, `task_success.png`;
- `figures/environment_transfer.png` — direct vs rag;
- `figures/roc_pr.png` — ROC/PR на frozen test;
- `figures/equal_budget.png` — corrected/harmed при бюджете проверок;
- `figures/layer_turn_maps.png` — PRE/POST × layer × turn;
- `figures/heatmap_modes_metrics.png` — матрица режим × метрика;
- `figures/heatmap_environment_mode.png`, `heatmap_stimulus_mode.png` — тепловые карты;
- `figures/confusion_matrix.png`, `figures/resources.png`;
- `figures/transfer_adaptive.png` — явный NA, если T08/adaptive не проводились.

## Как читать

Сначала проверьте `decision_coverage` и `judge_coverage`. Низкое покрытие или `PENDING` делает сравнение предварительным. Графики не утверждают превосходство метода: они строятся только по сохранённым данным. Полный протокол — `ML_SECURITY_TZ.md`.
