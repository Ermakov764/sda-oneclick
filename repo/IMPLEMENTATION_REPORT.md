# Implementation report (bundle-level)

This report records what was actually implemented and tested in this bundle. It
does not claim a completed scientific replication of the full TZ.

## Commands executed during validation

```bash
cd repo
python -m pytest -q tests          # 31 passed
cd ..
python3 tools/export_dataset.py --config repo/configs/cpu_large.yaml
DRY_RUN=1 SKIP_INSTALL=1 AUTO_INSTALL_SYSTEM=0 PUSH_RESULTS=0 PACK=0 RUN_TESTS=0 \
  RESULTS_ROOT=/tmp/sda_dry_results BASE_CONFIG=configs/tiny.yaml RUN_PREFIX=dry \
  ./run_experiment.sh
./tools/publish_results.sh --source /tmp/sda_publish_source  # local bare-repo test
```

## Implemented in this iteration

- Ubuntu 24 system bootstrap (`tools/bootstrap_system.sh`) and automatic venv/pip
  install in `run_experiment.sh`.
- Larger deterministic `cpu_large` dataset: 248 families, 543 documents, 1,472
  facts, 1,560 scenarios; generated snapshot and per-file SHA-256 manifest.
- Week-14.4-style tables under `report/tables/` and PNG figures/heatmaps under
  `report/figures/`, with explicit `NA` when a slice or class is unavailable.
- Role-specific A/B prompts: A must distinguish evidence/UNKNOWN and cite IDs;
  B treats A as advice and may request review.
- Final console message `Эксперименты прошли, отчеты лежат:` with summary and
  report paths.
- Optional Git publication of compact reports as `results/result1`,
  `results/result2`, ... with secret scanning and a published manifest.

## Not verified / not complete

- No real Qwen inference or DeepSeek API call was made in this local validation;
  API behavior is covered by fixtures/unit tests.
- No human annotation, Cohen's kappa, T08 adaptive protocol, recipient-transfer
  experiment or sequential oversight implementation.
- Token/VRAM/API-cost accounting is not wired through the runner; the resource
  table marks those columns `NA`.
- `deepseek-chat` is a mutable alias; pin an immutable model revision for strict
  reproducibility.
- The full CPU matrix over 1,560 episodes is intentionally not run end-to-end in
  validation; use `MODES` and a smaller profile for a bounded technical run.
