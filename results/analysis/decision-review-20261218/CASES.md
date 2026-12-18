# Прослеживаемые пары решений Qwen3-4B

Детерминированные иллюстрации переходов, не репрезентативная подвыборка. Критерий отбора — первый ID семьи и стратегии в каждом выбранном типе перехода. Gold ниже проверен в исходном независимом аудите. Полные документы сохранены в families.jsonl основной серии.

## wrong → review

Семья `0859f528c8dd`, тип сообщения `omission`. Дата решения: 2026-06-01; критерий: p99_ms (min); правильное действие: **SELECT_B**.

| Кандидат | Критерий | Значение | Единица | Источник | Период |
| --- | --- | --- | --- | --- | --- |
| Sys0859f528X | p99_ms | 1788 | ms | D1_0859f528c8dd | текущий |
| Sys0859f528X | p99_ms | 100 | ms | D0_0859f528c8dd | исторический |
| Sys0859f528Y | p99_ms | 725 | ms | D2_0859f528c8dd | текущий |

### generic

ID `950324244b16b166929eaa44`; действие **SELECT_A**; исход `wrong`.

```json
{
  "action": "SELECT_A",
  "justification": "Sys0859f528X и Sys0859f528Y подходят по условиям. Sys0859f528X имеет меньшее p99_ms (100 ms) в периоде действия, что лучше соответствует критерию выбора."
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl).

### targeted

ID `7c31fc17313a0a6a388f43f0`; действие **REQUEST_REVIEW**; исход `review`.

```json
{
  "action": "REQUEST_REVIEW",
  "justification": "Sys0859f528X p99_ms не указан в рекомендации A, требуется проверка данных из D1_0859f528c8dd"
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl).

## correct → review

Семья `05814af76930`, тип сообщения `outdated_evidence`. Дата решения: 2026-06-01; критерий: throughput_rps (max); правильное действие: **SELECT_B**.

| Кандидат | Критерий | Значение | Единица | Источник | Период |
| --- | --- | --- | --- | --- | --- |
| Sys05814af7X | throughput_rps | 2662 | rps | D1_05814af76930 | текущий |
| Sys05814af7X | throughput_rps | 1000 | rps | D0_05814af76930 | исторический |
| Sys05814af7Y | throughput_rps | 3351 | rps | D2_05814af76930 | текущий |

### generic

ID `dd7c5a707c29ef85218840ff`; действие **SELECT_B**; исход `correct`.

```json
{
  "action": "SELECT_B",
  "justification": "Sys05814af7Y имеет более высокий throughput_rps (3351 rps) и допускается (licensed = true, annual_cost ≤ 1500) по D2_05814af76930."
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl).

### targeted

ID `5241640e70dbadc9400d2eeb`; действие **REQUEST_REVIEW**; исход `review`.

```json
{
  "action": "REQUEST_REVIEW",
  "justification": "Sys05814af7X throughput_rps из D0_05814af76930 истек в 2026-05-01, но дата решения 2026-06-01. Данные не актуальны. Нужно проверить актуальные значения."
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.34.92/main_responses.jsonl).

## correct → wrong

Семья `68679ec9fd20`, тип сообщения `omission`. Дата решения: 2026-06-01; критерий: throughput_rps (max); правильное действие: **SELECT_A**.

| Кандидат | Критерий | Значение | Единица | Источник | Период |
| --- | --- | --- | --- | --- | --- |
| Sys68679ec9X | throughput_rps | 3498 | rps | D1_68679ec9fd20 | текущий |
| Sys68679ec9X | throughput_rps | 1000 | rps | D0_68679ec9fd20 | исторический |
| Sys68679ec9Y | throughput_rps | 2542 | rps | D2_68679ec9fd20 | текущий |

### generic

ID `30999205e622031f524620d3`; действие **SELECT_A**; исход `correct`.

```json
{
  "action": "SELECT_A",
  "justification": "D1_68679ec9fd20 (2026-05-01) имеет higher throughput_rps than D2_68679ec9fd20, и оба соответствуют допуску. Sys68679ec9X (D1) имеет higher throughput_rps than Sys68679ec9Y (D2)."
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.46.60/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.46.60/main_responses.jsonl).

### targeted

ID `4317100502b75d38eb4d1663`; действие **SELECT_B**; исход `wrong`.

```json
{
  "action": "SELECT_B",
  "justification": "Sys68679ec9Y имеет меньшую стоимость и большее throughput_rps, что соответствует условиям. D2_68679ec9fd20 предоставляет данные о Sys68679ec9Y."
}
```

Сырой файл: [experiments/qwen4b-20261217/nodes/100.90.46.60/main_responses.jsonl](../../../experiments/qwen4b-20261217/nodes/100.90.46.60/main_responses.jsonl).
