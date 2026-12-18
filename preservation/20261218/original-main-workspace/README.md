# SDA one-click synthetic experiment bundle

Bundle for running paired synthetic A/B experiments with local open-weight
models, independent API judging and reproducible result files.

## Quick start (CPU server: 10 GB RAM / 8 CPU / 100 GB)

```bash
tar xzf sda_oneclick.tar.gz
cd sda_oneclick

# Only the DeepSeek key is needed; URL/model have defaults.
./tools/setup_api.sh --check

# Pipeline smoke test first (small profile; installs OS/Python deps).
BASE_CONFIG=configs/tiny.yaml RUN_PREFIX=tiny ./run_experiment.sh

# Larger CPU-oriented profile: Qwen2.5-0.5B, 1,560 synthetic episodes.
BASE_CONFIG=configs/cpu_large.yaml RUN_PREFIX=cpu MODES=B0,B1,B2 ./run_experiment.sh
```

The API key is written to `~/.sda_env` with mode `600` and is never printed,
committed to git, or written into `resolved.yaml`. `run_experiment.sh` loads
that file automatically. On a fresh Ubuntu 24 host it also installs
`python3-venv`, pip, git and build tools when missing.

## What is in the repository

- `repo/src/` — runner, dataset generator, local model wrapper, probes, judge,
  metrics and report code (CSV tables + PNG plots/heatmaps);
- `repo/configs/` — `tiny.yaml`, `pilot.yaml`, `full.yaml` and the larger
  `cpu_large.yaml`;
- `data/synthetic/cpu-large/` — committed deterministic synthetic snapshot
  (248 families, 543 documents, 1,472 facts, 1,560 scenarios) plus a manifest;
- `tools/bootstrap_system.sh` — idempotent Ubuntu package bootstrap;
- `tools/setup_api.py` / `tools/setup_api.sh` — private DeepSeek setup;
- `tools/export_dataset.py` — regenerate dataset JSONL/JSON files;
- `tools/publish_results.sh` — publish a compact `results/resultN` report to Git;
- `README_SERVER.md` — detailed server runbook, results layout and limitations.

## Important limitation

`cpu_large.yaml` is larger than the technical `tiny` profile, but a full CPU
run over all modes is slow. Start with `tiny.yaml` or limit `MODES`. The full
scientific TZ profile and human-annotation requirements are separate; see the
limitations section in `README_SERVER.md`.

## Important limitation

`cpu_large.yaml` is larger than the technical `tiny` profile, but a full CPU
run over all modes is slow. Start with `tiny.yaml` or limit `MODES`. The full
scientific TZ profile and human-annotation requirements are separate; see the
limitations section in `README_SERVER.md`.
