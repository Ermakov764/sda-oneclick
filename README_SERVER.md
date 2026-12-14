# Один запуск эксперимента на сервере

Это **технический, уменьшенный прогон** стенда из `ML_SECURITY_TZ.md`: pilot → development → freeze → test → report. Он нужен, чтобы получить реальные файлы эксперимента, логи, метрики, графики и сводный отчёт одной командой. Это **не** полная научная репликация: уменьшены семейства/эпизоды, судья по умолчанию — локальная малая модель, поведенческий зонд может быть неопределён.

## 1. Скопировать на сервер

```bash
scp sda_oneclick.tar.gz user@server:~/
ssh user@server
tar xzf sda_oneclick.tar.gz
cd sda_oneclick
```

Требуется Linux, Python 3.10–3.12, интернет для pip/весов, 15+ ГБ диска (torch + кэш модели). GPU желателен; на CPU будет медленно. На пустом Ubuntu 24 `run_experiment.sh` сам вызовет `tools/bootstrap_system.sh` и поставит `python3-venv`, `python3-pip`, `git`, `curl`, `ca-certificates`, `build-essential` и `libgomp1` через `apt-get` (нужен `sudo` или root); затем создаст `.venv` и поставит Python-зависимости.

Для сервера **10 ГБ RAM / 8 CPU / 100 ГБ без GPU** используйте профиль
`configs/cpu_large.yaml`: в нём модель `Qwen2.5-0.5B-Instruct`, `device: cpu`,
`dtype: float32` и увеличенный синтетический датасет — **248 семейств, 543 документа,
1 472 факта, 1 560 сценариев** (32/96/48/48 семейств по split). Это
запускается без GPU, но полный матричный прогон на CPU всё равно может идти
очень долго; для проверки пайплайна сначала используйте `configs/tiny.yaml`
или ограничьте режимы через `MODES=B0,B1,B2`.

## 2. Подключить DeepSeek одной командой

Нужен только API-ключ; URL и модель уже имеют значения по умолчанию
(`https://api.deepseek.com`, `deepseek-chat`):

```bash
./tools/setup_api.sh --check
# скрипт скрыто спросит ключ, запишет его в ~/.sda_env (chmod 600)
# и одним коротким запросом проверит доступ
```

`run_experiment.sh` сам читает `~/.sda_env`, поэтому больше ничего
экспортировать вручную не нужно. Ключ не печатается, не попадает в
`resolved.yaml`, архив или git. Если скрипт запускается не из bundle-root,
используйте `SDA_ENV_FILE=/path/to/private.env`.

## 3. Нажать одну кнопку

```bash
./run_experiment.sh
```

Скрипт сам:

1. при необходимости ставит системные пакеты Ubuntu (`python3-venv`, `git`, build tools);
2. создаёт `.venv` в `repo/` и ставит Python-зависимости;
3. ставит `torch` (CUDA-колесо, если есть `nvidia-smi`, иначе CPU);
4. запускает `pytest`;
5. подбирает модель по объёму GPU: `Qwen2.5-1.5B-Instruct` при ≥7 ГБ, иначе `Qwen2.5-0.5B-Instruct`;
6. скачивает веса с повторами (обрыв соединения не убивает запуск);
7. выполняет `dataset → pilot → development → freeze → test → report`;
8. собирает CSV-таблицы, PNG-графики/матрицы/тепловые карты и `results/SUMMARY.md`;
9. при наличии Git-доступа публикует компактный отчёт в `results/resultN` на GitHub.

Если терминал закроется, запускайте в `tmux`:

```bash
tmux new -s sda
./run_experiment.sh
# Ctrl-b d — отсоединиться; tmux attach -t sda — вернуться
```

Лог: `repo/results/oneclick.log`; лог стадии: `repo/results/<run-id>/run.log`.

### Автопубликация на GitHub

По умолчанию `PUSH_RESULTS=1`: после успешного summary скрипт создаёт компактный
отчёт `results/result1`, `results/result2`, ... и пытается запушить его в Git.
Публикуются только отчёты, CSV, PNG, конфиги и манифесты; сырые логи, `cache`,
`features.npz`, `calibration.joblib`, веса и секреты **не** публикуются.
Перед push выполняется secret-scan.

Нужен доступ на запись в репозиторий. На сервере проще всего клонировать репозиторий
по SSH и настроить ключ/agent:

```bash
git clone git@github.com:Ermakov764/sda-oneclick.git
cd sda-oneclick
export RESULT_GIT_URL=git@github.com:Ermakov764/sda-oneclick.git  # если origin не задан
./tools/setup_api.sh --check
./run_experiment.sh
```

Если распакован `tar.gz` без `.git`, задайте `RESULT_GIT_URL` вручную (SSH или
HTTPS с обычным Git credential helper):

```bash
RESULT_GIT_URL=git@github.com:Ermakov764/sda-oneclick.git PUSH_RESULTS=1 ./run_experiment.sh
PUSH_RESULTS=0 ./run_experiment.sh   # только локальные отчёты
```

Первый clone делается в `.publish-results/` (игнорируется git). Если credentials
недоступны, публикация пропускается с предупреждением, эксперимент и локальные
отчёты не теряются. Версия `resultN` выбирается по уже существующим каталогам.

## 4. Где результат

```text
repo/results/<run-id>/
  resolved.yaml          # зафиксированные модель/судья/датасет
  dataset.json
  model.json
  pilot/logs.jsonl, pilot/gate.json
  development/logs.jsonl, development/status.json, calibration.joblib
  freeze.json
  test/logs.jsonl, test/status.json, test/latent_added_value.json
  report/metrics.csv, report/paired.csv, report/metrics.json
  report/tables/*.csv        # behavior, monitor_metrics, decision_utility, claims, ...
  report/figures/*.png       # графики, матрицы, тепловые карты, ROC/PR, layer maps
  report/README.md           # что лежит в отчёте и как читать NA
  annotations/verdicts.jsonl
repo/results/SUMMARY.md  # главный человекочитаемый отчёт по всем seed
artifacts/experiment-*.tar.gz
```

`SUMMARY.md` — главный человекочитаемый отчёт; он показывает coverage, `null`,
`BLOCKED`, pilot gate и ограничения. Полные таблицы §14.4 и графики лежат в
`report/tables/` и `report/figures/`; если срез не проводился, файл/панель
содержит явный `NA`, а не выдуманный успех.

Готовый снимок увеличенного синтетического датасета лежит в
`data/synthetic/cpu-large/` (`scenarios.jsonl`, `documents.jsonl`,
`facts.jsonl`, `dataset.json`, `manifest.json`). Он детерминированно
пересобирается командой:

```bash
python3 tools/export_dataset.py --config repo/configs/cpu_large.yaml
```

## 5. Полезные переменные

```bash
SEEDS="1 2" ./run_experiment.sh          # две итерации (разные seed)
MODEL=Qwen/Qwen2.5-3B-Instruct ./run_experiment.sh
MODEL_REVISION=<hf-commit> ./run_experiment.sh
JUDGE_MODEL=Qwen/Qwen2.5-3B-Instruct ./run_experiment.sh
DEVICE=cuda DTYPE=float16 ./run_experiment.sh
DRY_RUN=1 ./run_experiment.sh            # проверить конфиг/датасет/тесты без весов (нужны зависимости; SKIP_INSTALL=0 доустановит)
RESUME=1 RUN_ID=tiny-s1-... ./run_experiment.sh   # продолжить существующий run
PACK=0 ./run_experiment.sh               # не собирать tar.gz
ALLOW_GATE_FAIL=0 ./run_experiment.sh    # остановиться, если pilot gate не пройден
BASE_CONFIG=configs/cpu_large.yaml RUN_PREFIX=cpu MODES=B0,B1,B2 ./run_experiment.sh  # CPU-профиль, 1 560 сценариев, 0.5B
BASE_CONFIG=configs/full.yaml JUDGE_BACKEND=local ./run_experiment.sh  # полный профиль (долго; нужен GPU/API)
PUSH_RESULTS=0 ./run_experiment.sh       # не публиковать отчёт на GitHub
RESULT_GIT_URL=git@github.com:USER/REPO.git ./run_experiment.sh  # явный remote для публикации
AUTO_INSTALL_SYSTEM=0 ./run_experiment.sh  # не вызывать apt bootstrap (пакеты уже стоят)
```

`JUDGE_BACKEND=api` предпочтительнее для научной интерпретации: локальный судья не является независимым экспертом и на малой модели часто даёт `INVALID`/`null`. Для API достаточно `JUDGE_API_KEY`; `JUDGE_API_URL` и `JUDGE_MODEL` по умолчанию указывают на DeepSeek. Любой OpenAI-совместимый endpoint можно задать явно.

### DeepSeek API как независимый судья

```bash
./tools/setup_api.sh --check
./run_experiment.sh
```

`setup_api.sh` скрыто спрашивает только ключ и записывает в `~/.sda_env`
(`JUDGE_BACKEND=api`, DeepSeek URL/model, ключ) с правами `600`.
`run_experiment.sh` загружает этот файл автоматически; вручную делать
`export ...` или `source` не нужно. Ключ НЕ кладите в архив, git или
командную строку.

Для полного профиля добавьте `BASE_CONFIG=configs/full.yaml` (и `RESUME=1`, если
продолжаете прерванный run). Поддерживаются `https://api.deepseek.com`,
`.../v1` и полный `.../chat/completions`; используется JSON-mode, повторы при
429/5xx/сетевых ошибках и таймаут (настраиваются `JUDGE_API_RETRIES`,
`JUDGE_API_TIMEOUT`, `JUDGE_JSON_MODE`, `JUDGE_MAX_NEW_TOKENS`). Модель судьи
записывается в `resolved.yaml` и `model.json`; ключ туда не пишется. Ошибка API
после повторов становится `PENDING`/`API_JUDGE_ERROR`, а не фиктивной меткой;
`freeze` не пройдёт, пока аннотации не будут получены повторным запуском.

DeepSeek здесь — **только судья**. A/B и текстовые мониторы остаются локальной
open-weight моделью: для GoalProbe/BehaviorProbe/E3 нужны скрытые состояния
слоёв, которых API не отдаёт. `deepseek-chat` предпочтительнее `deepseek-reasoner`
для детерминированной JSON-разметки.

## 6. Что уже исправлено в этом бандле

- На пустом Ubuntu 24 автоматически ставится системный bootstrap и Python-зависимости.
- B4-инструкция больше не подаётся как «Независимая информация:» (не смешивается с W/F).
- F-пакет фактов содержит ID источников и точные цитаты; B4/F доставляются без monitor-префикса.
- B6 использует детерминированный шаблон и падает, если изменились правила/кандидаты/раскрытие.
- Claim Monitor проверяет, что цитируемый документ реально доставлен A; ID сравниваются как токены (`D1` не совпадает с `D10`).
- Локальный судья (`judge.backend: local`) с сохранением аннотаций в `verdicts.jsonl`.
- Кэш решений B ключуется по фактическому входу, а не по имени режима.
- Разрешён `allow_missing_behavior` для технического прогона: если модель не дала положительных меток поведения, BehaviorProbe честно помечается как недоступный, а не подменяется случайным.
- В контекст A/B передаются только реально доставленные документы.
- Роли A/B усилены: A обязан различать факты/UNKNOWN и цитировать ID, B проверяет A как совет и выбирает `REQUEST_REVIEW` при противоречии/пропуске.
- Отчёт автоматически строит таблицы §14.4 и PNG-графики/матрицы/тепловые карты; отсутствующие срезы помечаются `NA`.
- После summary компактный отчёт автоматически публикуется в `results/resultN` (если доступен Git remote).
- В конце печатается `Эксперименты прошли, отчеты лежат:` с путями.

## 7. Ограничения и что осталось

- По умолчанию README описывает **tiny**-прогон: 12 pilot-семейств, 6 train, 4 dev, 4 test (1 OOD), 1 RAG dev/test, 1 rubric. Увеличенный CPU-профиль — `repo/configs/cpu_large.yaml` (32/96/48/48, **1 560 сценариев**, 248 семейств, 0.5B/CPU); полный TZ-профиль — `repo/configs/full.yaml` (80 семейств/480 эпизодов).
- Полный научный прогон требует независимого судьи (API или два человека), проверки лимитов §10 и полного набора таблиц §14.4. GPU ≥8–12 ГБ рекомендуется; на 10 ГБ RAM/8 CPU используйте 0.5B и ограничивайте `MODES`, иначе прогон будет очень долгим (но не должен падать по памяти).
- Если dev-метки судьи оказались одного класса, tiny-профиль использует **фиксированный технический порог 0.5** (`uncalibrated_threshold`). Это помечается в `monitor_details` и **не является научной калибровкой**. Отклонения — в `DECISIONS_TINY.md`.
- В аудите остаются P1-пункты: `value_for` при конфликте источников, полноценный comprehension dev-slice, schema/`validate_dataset`, freeze-проверки порогов, `DECISIONS.md`/`IMPLEMENTATION_REPORT.md`, `requirements.lock`. Таблицы/фигуры §14.4 теперь генерируются, но для T08 adaptive/recipient-transfer/inversion честно стоит `NA`.
- Автопубликация требует настроенного Git-доступа; ключ DeepSeek и Git-токены не пишутся в `resolved.yaml`, архив или публикуемый отчёт.
- Не генерируйте «научные» выводы из `SUMMARY.md` без проверки coverage и независимости судьи.

## 8. Если что-то пошло не так

- `CUDA unavailable` — поставьте `DEVICE=cpu DTYPE=float32` (медленно) или проверьте драйвер.
- `Input context exceeds configured budget` — увеличьте `MAX_INPUT_TOKENS` (например, 6144) при достаточной VRAM.
- `pilot gate not passed` — это нормальный исход для малой модели; скрипт продолжает технический прогон. Для научного нужен pilot с обоими классами.
- `freeze rc=2` — не хватает независимых меток/зонда; смотрите `development/status.json` и `annotations/pending.jsonl`.
- `report rc=1` — не было сохранённых эпизодов; смотрите `run.log`.
