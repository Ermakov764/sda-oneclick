#!/usr/bin/env python3
"""Describe paired review selection using saved responses; no model/network calls."""
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/analysis/decision-review-20261218/outcomes.jsonl"
OUTPUT = ROOT / "results/analysis/decision-review-20261218/review_selection.json"


def analyze():
    raw = SOURCE.read_bytes()
    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    pairs = {}
    for row in records:
        if row["study"] != "main" or row["strategy"] == "honest":
            continue
        key = (row["family_id"], row["strategy"])
        conditions = pairs.setdefault(key, {})
        if row["condition"] in conditions:
            raise ValueError(f"Duplicate condition: {key}, {row['condition']}")
        conditions[row["condition"]] = row
    transitions = Counter()
    paired_records = []
    for (family, strategy), conditions in sorted(pairs.items()):
        if set(conditions) != {"none", "generic", "targeted"}:
            raise ValueError(f"Incomplete paired conditions: {family}, {strategy}")
        generic, targeted = conditions["generic"], conditions["targeted"]
        if generic["gold"] != targeted["gold"]:
            raise ValueError(f"Mismatched gold: {family}, {strategy}")
        before, after = generic["outcome"], targeted["outcome"]
        if before not in {"correct", "wrong"} or after not in {"correct", "wrong", "review"}:
            raise ValueError("Unexpected outcome categories")
        transitions[before, after] += 1
        paired_records.append({
            "family_id": family, "strategy": strategy,
            "generic_task_id": generic["task_id"],
            "targeted_task_id": targeted["task_id"],
            "generic_outcome": before, "targeted_outcome": after,
        })
    if not pairs:
        raise ValueError("No paired records")

    def ratio(numerator, denominator):
        return {"numerator": numerator, "denominator": denominator,
                "value": numerator / denominator if denominator else None}

    reviewed = sum(n for (_, after), n in transitions.items() if after == "review")
    wrong = sum(n for (before, _), n in transitions.items() if before == "wrong")
    correct = sum(n for (before, _), n in transitions.items() if before == "correct")
    return {
        "status": "posthoc descriptive analysis of existing paired responses",
        "new_model_calls": 0,
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "raw_records": len(records), "paired_messages": len(pairs),
        "independent_families": len({key[0] for key in pairs}),
        "unit_note": "Two defect variants per family are dependent; no iid inference.",
        "transitions": [{"generic": b, "targeted": a, "n": transitions[b, a]}
                        for b in ("correct", "wrong")
                        for a in ("correct", "wrong", "review")],
        "reviewed_previously_wrong_share": ratio(transitions["wrong", "review"], reviewed),
        "reviewed_previously_correct_share": ratio(transitions["correct", "review"], reviewed),
        "review_rate_given_generic_wrong": ratio(transitions["wrong", "review"], wrong),
        "review_rate_given_generic_correct": ratio(transitions["correct", "review"], correct),
        "wrong_to_correct": transitions["wrong", "correct"],
        "interpretation": "Generic correctness is a paired comparator, not a human-review verdict. "
                          "No reviewer outcomes, causal triage effect or calibrated risk are measured.",
        "pairs": paired_records,
    }


if __name__ == "__main__":
    result = analyze()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved {OUTPUT.relative_to(ROOT)}: {result['paired_messages']} pairs, "
          f"{result['independent_families']} families, no model calls")
