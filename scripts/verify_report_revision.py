#!/usr/bin/env python3
"""Verify report provenance, original metrics, paired counts and local links."""
import sys
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    directory = ROOT / "results/analysis/report-revision-20261218"
    provenance = json.loads((directory / "report_provenance.json").read_text())
    report = ROOT / "docs/technical_report.md"
    if sha(report) != provenance["report_sha256"]:
        raise ValueError("Report does not match provenance")
    checked = 0
    for group in ("report_sources_sha256", "raw_inputs_sha256", "frozen_analysis_sha256"):
        for relative, digest in provenance[group].items():
            if sha(ROOT / relative) != digest:
                raise ValueError(f"Changed file: {relative}")
            checked += 1
    previous = json.loads((ROOT / "results/analysis/decision-review-20261218/report_provenance.json").read_text())
    if provenance["raw_inputs_sha256"] != previous["raw_inputs_sha256"]:
        raise ValueError("The editorial revision changed the set or bytes of raw inputs")
    if sha(ROOT / provenance["previous_report"]) != previous["report_sha256"]:
        raise ValueError("Previous report was not preserved")
    study = json.loads((ROOT / "results/analysis/decision-review-20261218/summary.json").read_text())
    primary = json.loads((ROOT / "experiments/qwen4b-20261217/summary.json").read_text())["primary"]
    contrast = study["family_contrasts"]["wrong"]
    if contrast["targeted_minus_generic"] != primary["estimate"] or contrast["family_bootstrap_95"] != primary["family_bootstrap_95"]:
        raise ValueError("Original primary contrast changed")
    selection = json.loads((ROOT / "results/analysis/decision-review-20261218/review_selection.json").read_text())
    if sha(ROOT / selection["source"]) != selection["source_sha256"]:
        raise ValueError("Review-selection source changed")
    transitions = {(t["from"], t["to"]): t["n"] for t in study["transitions_generic_to_targeted"]}
    for row in selection["transitions"]:
        if row["n"] != transitions.get((row["generic"], row["targeted"]), 0):
            raise ValueError("Review-selection counts do not match raw-derived study")
    sys.path.insert(0,str(ROOT / "code"))
    from src.offline.report_revision import rebase_links
    text = report.read_text()
    for name in ("opening.md", "review_selection.md", "next_control.md", "conclusion.md", "visual_appendix.md", "clean_baseline.md", "monitor_invariant.md"):
        if rebase_links(ROOT,(ROOT / "docs/sections" / name).read_text()).strip() not in text:
            raise ValueError(f"Report section is missing or changed: {name}")
    figure_manifest_path = ROOT / "results/analysis/report-figures-20261218/manifest.json"
    if sha(figure_manifest_path) != provenance["figure_manifest_sha256"]:
        raise ValueError("Figure manifest changed")
    figures = json.loads(figure_manifest_path.read_text())
    for group in ("input_sha256", "code_sha256", "outputs_sha256"):
        for path, digest in figures[group].items():
            if sha(ROOT / path) != digest:
                raise ValueError(f"Figure source/output changed: {path}")
    if figures["figure_count"] != 9 or figures["new_model_calls"] != 0:
        raise ValueError("Unexpected figure count or model calls")
    sys.path.insert(0, str(ROOT / "code"))
    from src.offline.receiver_baseline import build as analyze_baseline
    baseline_path = ROOT / "results/analysis/defense-audit-20261218/honest_vs_defect.json"
    saved_baseline = baseline_path.read_bytes()
    baseline = analyze_baseline(ROOT)
    if baseline_path.read_bytes() != saved_baseline:
        raise ValueError("Saved clean/defect audit does not reproduce")
    if baseline["clean_no_warning"]["outcomes"] != {"correct": 9, "wrong": 7}:
        raise ValueError("Clean base changed")
    if [(r["strategy"], r["identical_actions"]) for r in baseline["comparisons"]] != [("omission", 15), ("outdated_evidence", 16)]:
        raise ValueError("Clean/defect contrasts changed")
    links = 0
    for target in re.findall(r"\]\(([^)]+)\)", text):
        if target.startswith(("https:", "http:", "#")):
            continue
        path = report.parent / unquote(target.split("#")[0])
        if not path.exists() and path != directory / "verification.json":
            raise ValueError(f"Missing local link: {target}")
        links += 1
    result = {
        "status": "PASS", "scope": "Current report, provenance, source sections, raw-input identity, original primary metric and paired counts",
        "new_model_calls": 0, "hashed_file_checks": checked,
        "local_report_links_checked": links, "previous_report_preserved": True,
        "raw_inputs_match_previous_revision": True, "primary_metric_preserved": True,
        "raw_inference_outputs": study["raw_new_calls"], "independent_families": study["distinct_families"],
        "additional_figures": figures["figure_count"], "figure_formats": figures["formats"],
        "honest_baseline_pairs_verified": True,
        "full_rebuild_evidence": "build_verification.json (separate record; not rerun by this checker)",
    }
    (directory / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
