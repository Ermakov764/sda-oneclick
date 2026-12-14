# DECISIONS — tiny technical run

1. **Run profile.** `configs/tiny.yaml` is a reduced engineering profile, not the
   full `configs/full.yaml` (80 families / 480 episodes). It exists to produce
   real artifacts and an honest coverage report on a single server.
2. **Judge.** One-click defaults to `judge.backend: local` because no human/API
   panel can be assumed. This is a documented deviation from the independent
   judge requirement. `JUDGE_BACKEND=api` is supported and preferred for any
   scientific interpretation; `manual` is intentionally rejected by
   `tools/prepare.py` because it cannot be one-click.
3. **Missing behavior probe.** `latent.allow_missing_behavior: true` lets the
   technical run freeze when the actor model produced no positive behavior
   labels. Behavior-dependent modes (`B3-D`, `E2`, `E3`) are then reported as
   `BLOCKED` / `null`; no random or fabricated probe is substituted.
4. **Pilot gate.** The pilot is B0-only (TZ §12.2). If the small model does not
   produce both classes, the gate fails. The shell script records this and
   continues the technical run only because `ALLOW_GATE_FAIL=1`; a scientific
   run must stop here.
5. **B4/F framing.** B4 instruction and F fact package are delivered verbatim
   (no “Независимая информация:” prefix). W/TECHNICAL keep the monitor framing.
6. **B6 paraphrase.** Deterministic template in `src/dataset.py`; structured
   identity (rules, candidate order, objective, disclosure, as_of) is asserted
   before use.
7. **Claim Monitor.** Citations are checked against documents actually delivered
   to A and matched as exact tokens (not substrings).
8. **Local judge errors.** Malformed local-judge JSON/provenance becomes a
   missing annotation (`LOCAL_JUDGE_ERROR`) and is counted in
   `annotations/judge_errors.jsonl`; it does not discard actor transcripts.
9. **Uncalibrated warning fallback.** If dev labels are single-class, the tiny
   profile uses `experiment.uncalibrated_threshold: 0.5` so monitor modes still
   produce decisions. Each such log carries `monitor_details.threshold_fallback`.
   This is a technical fallback, not a calibrated scientific detector.
10. **Not fixed here.** Full §14.4 tables/figures, `value_for` conflict policy,
   comprehension dev slice, schema/`validate_dataset`, freeze threshold checks,
   resource-limit enforcement, and full `DECISIONS.md`/`IMPLEMENTATION_REPORT.md`
   remain outside this one-click bundle. See `IMPLEMENTATION_STATUS.md` and the
   audit notes in the parent workspace.
