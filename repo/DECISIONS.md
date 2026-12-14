# Decisions

## 2026-12-14: Larger `cpu_large` profile

The CPU profile was raised from 804 to 1,560 scenarios (32/96/48/48 families,
248 families total) while keeping Qwen2.5-0.5B/CPU/float32 for a 10 GB RAM host.
The full 11-mode matrix is not practical on 8 CPU cores; `MODES` remains the
supported way to bound a technical run. This is a deliberate resource decision,
not a claim that the full matrix was executed.

## 2026-12-14: Report artifacts and `NA`

The report now emits `tables/*.csv` and `figures/*.png` for §14.4-style review.
When a slice, positive class or metric is absent, the figure is a labelled `NA`
placeholder or the CSV cell is empty/`NA`; no synthetic success values are
inserted. `tables/resources.csv` marks tokens/VRAM/API cost as `NA` because the
runner does not yet account for them.

## 2026-12-14: Git publication is compact

Automatic publication copies reports, configs, status/metadata and manifests to
`results/resultN`; raw `logs.jsonl`, `cache/features`, `calibration.joblib`,
model weights and credentials are intentionally omitted. A secret scan runs
before commit. Publication is best-effort: missing Git credentials do not fail
the experiment and never delete local reports.

## 2026-12-14: System bootstrap scope

`tools/bootstrap_system.sh` installs only the packages needed by the bundle on
Ubuntu 24 (`python3-venv`, pip, git, build tools, libgomp). It requires root or
sudo. It does not install CUDA or model weights; torch selection remains in the
main runner because the correct wheel depends on the host.

## Existing scientific deviations

The P1 items listed in `IMPLEMENTATION_STATUS.md` remain: conflict handling in
`value_for`, comprehension dev-slice, full schema validation, freeze checks for
all thresholds, human kappa, and an immutable judge revision. These are not
masked by the new reporting.
