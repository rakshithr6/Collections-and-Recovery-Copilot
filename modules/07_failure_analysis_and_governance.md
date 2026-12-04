# Module 07 — Failure Analysis, Governance Pack & Final Verification

## Goal
Document >= 3 real failures from committed Phoenix traces, author the citation-gated governance pack, verify every citation programmatically, and run a clean-clone check.

## Files to Create
- `docs/failure-analysis.md` (>= 3 real failures citing exact `run_id` + `span_id` from frozen `traces/phoenix_spans.parquet` or `logs/tool_calls.jsonl`, with root cause & fix)
- `docs/risk-register.md` (OWASP LLM Top 10 / NIST AI RMF table citing committed controls)
- `docs/model-card.md` (Gemini model, synthetic data, limitations, citing `docs/failure-analysis.md`)
- `docs/compliance.md` (EU AI Act, NIST AI RMF, India DPDP -> control -> evidence artifact)
- `docs/output-risk.md` (low/med/high tiers, gating, real run sample)
- `scripts/check_citations.py` (verifies every cited file path, `run_id`, `span_id`, and log record resolves)
- `README.md` (complete runbook with Command 1, Command 2, `pytest`, architecture, and artifact table)

## Tests & Verification
1. `pytest` (all 4 test files pass).
2. `python scripts/check_citations.py` passes with 0 unresolved citations.
3. Clean-clone / fresh-venv verification of Command 1 (`cli run`) and Command 2 (`regenerate_evidence.py`).
4. `git status` confirms no secrets or `.env` are tracked.
