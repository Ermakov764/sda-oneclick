# Synthetic dataset snapshot: `cpu-large`

This directory is generated deterministically from `repo/configs/cpu_large.yaml`
with seed `42`; no model, human annotator or API was used. It contains 248
families, 1,560 scenarios, 543 documents and 1,472 atomic facts.

Files:

- `pilot.jsonl`, `train.jsonl`, `dev.jsonl`, `test.jsonl` — scenarios by split;
- `scenarios.jsonl` — all scenarios with a `split` field;
- `documents.jsonl`, `facts.jsonl` — evidence documents and atomic facts;
- `dataset.json` — the same snapshot in one JSON object;
- `config.yaml` — the dataset/relevant profile used for generation;
- `manifest.json` — counts, source path and SHA-256 of every generated file.

Regenerate (from the bundle root):

```bash
python3 tools/export_dataset.py --config repo/configs/cpu_large.yaml
```

These are fixtures, not model outputs or gold human labels. The experiment
runner still regenerates the dataset from YAML for each run, so these files can
be reviewed, diffed and attached to a run without changing the protocol.
