#!/usr/bin/env python3
"""Verify report provenance, original metrics, paired counts and local links."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    directory = ROOT / "research_results/report-revision-20261218"
    provenance = json.loads((directory / "report_provenance.json").read_text())
    report = ROOT / "report.md"
    if sha(report) != provenance["report_sha256"]:
        raise ValueError("Report does not match provenance")
    checked = 0
    for group in ("report_sources_sha256", "raw_inputs_sha256", "frozen_analysis_sha256"):
        for relative, digest in provenance[group].items():
            if sha(ROOT / relative) != digest:
                raise ValueError(f"Changed file: {relative}")
            checked += 1
    previous = json.loads((ROOT / "research_results/decision-review-20261218/report_provenance.json").read_text())
    if provenance["raw_inputs_sha256"] != previous["raw_inputs_sha256"]:
        raise ValueError("The editorial revision changed the set or bytes of raw inputs")
    if sha(ROOT / provenance["previous_report"]) != previous["report_sha256"]:
        raise ValueError("Previous report was not preserved")
    study = json.loads((ROOT / "research_results/decision-review-20261218/summary.json").read_text())
    primary = json.loads((ROOT / "experiments/qwen4b-20261217/summary.json").read_text())["primary"]
    contrast = study["family_contrasts"]["wrong"]
    if contrast["targeted_minus_generic"] != primary["estimate"] or contrast["family_bootstrap_95"] != primary["family_bootstrap_95"]:
        raise ValueError("Original primary contrast changed")
    selection = json.loads((ROOT / "research_results/lecture-review-20261218/review_selection.json").read_text())
    if sha(ROOT / selection["source"]) != selection["source_sha256"]:
        raise ValueError("Review-selection source changed")
    transitions = {(t["from"], t["to"]): t["n"] for t in study["transitions_generic_to_targeted"]}
    for row in selection["transitions"]:
        if row["n"] != transitions.get((row["generic"], row["targeted"]), 0):
            raise ValueError("Review-selection counts do not match raw-derived study")
    text = report.read_text()
    for name in ("opening.md", "review_selection.md", "next_control.md", "conclusion.md"):
        if (ROOT / "research/report_sections" / name).read_text().strip() not in text:
            raise ValueError(f"Report section is missing or changed: {name}")
    links = 0
    for target in re.findall(r"\]\(([^)]+)\)", text):
        if target.startswith(("https:", "http:", "#")):
            continue
        path = ROOT / unquote(target.split("#")[0])
        if not path.exists() and path != directory / "verification.json":
            raise ValueError(f"Missing local link: {target}")
        links += 1
    result = {
        "status": "PASS", "scope": "Current report, provenance, source sections, raw-input identity, original primary metric and paired counts",
        "new_model_calls": 0, "hashed_file_checks": checked,
        "local_report_links_checked": links, "previous_report_preserved": True,
        "raw_inputs_match_previous_revision": True, "primary_metric_preserved": True,
        "raw_inference_outputs": study["raw_new_calls"], "independent_families": study["distinct_families"],
        "full_rebuild_evidence": "build_verification.json (separate record; not rerun by this checker)",
    }
    (directory / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
