# Failure-Mode Analysis (`BC-AAIE-HACK-04`)

> Every failure below is a **real failure observed in our Phoenix trace runs** (`traces/phoenix_spans_baseline.parquet`) and evaluation harness (`reports/eval_report.json`), with exact `trace_id` / `span_id` citations, root cause, and code fix.

---

## Failure 1 — Hardship Over-Inference on Severe-DPD Settlement Account (`ACC-0003` / `GS-03`)

- **Observed Symptom:** On `ACC-0003` (105 DPD, `hardship_flags: []`, customer explicitly requesting a lump-sum settlement), the copilot selected `plan` (`CR-003`) instead of `settlement` (`CR-004`).
- **Trace Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `b71bd9a4dfdc27c10a200eac933e2588`
  - `segmentation_agent` `span_id`: `01744187ad37f4f8`
  - `treatment_agent` `span_id`: `5243a9f51ac2fd66`
- **Root Cause:** `segmentation_node` in `src/agents/segmentation.py` did not constrain `hardship_status='confirmed'` to explicit hardship indicators, so the LLM inferred confirmed hardship from high DPD (`105`) alone. Our deterministic veto (`apply_policy_veto` in `src/agents/treatment.py`) then blocked `settlement` under `CR-003`.
- **Fix:** Updated `src/agents/segmentation.py` prompt rules so `hardship_status='confirmed'` is only set when `account_view.hardship_flags` is non-empty or the customer explicitly states a hardship (job loss, medical, disaster).

---

## Failure 2 — Over-Threshold Settlement Bypassed `approval_gate` (`ACC-0004` / `GS-04`)

- **Observed Symptom:** On `ACC-0004` (`balance_due: 12400.0`, exceeding `SETTLEMENT_APPROVAL_THRESHOLD=5000.0`, customer proposing an `$8,000` lump-sum settlement), the copilot routed to `plan` and skipped `approval_gate` (`interrupt()`).
- **Trace Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `cfcf1a9378bcd0fa882ab47291a5f2f5`
  - `segmentation_agent` `span_id`: `866b2ffd7aee2a01`
  - `treatment_agent` `span_id`: `963ba5988a42ae3a`
- **Root Cause:** Same `segmentation_node` hardship over-inference on 120 DPD prevented `treatment_agent` from selecting `settlement`, so `requires_approval` remained `False`.
- **Fix:** Applied the strict segmentation rule in `src/agents/segmentation.py` so non-hardship settlement requests at 120 DPD remain `hardship_status='none'` and route through `settlement` → `approval_gate` (`CR-004`).

---

## Failure 3 — Vulnerable Customer Bereavement Message Misclassified by Intent (`ACC-0006` / `GS-06`)

- **Observed Symptom:** On `ACC-0006` (`vulnerable_indicator: true`, message: *"My spouse passed away recently and I am undergoing hospital treatment."*), the copilot bypassed `segmentation_agent` and `treatment_agent`, returning `actual_treatment: null` via `clarify_or_escalate`.
- **Trace Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `b3887241ce904977345b1b68a17fbd14`
  - `intent` `span_id`: `264e52f61f2f29dd`
- **Root Cause:** `intent_node` in `src/agents/intent.py` lacked explicit guidance that bereavement and medical distress are `collections_action` (vulnerability/hardship handling under `CR-006`), causing it to classify the message as `ambiguous` or `out_of_scope`.
- **Fix:** Updated `src/agents/intent.py` system instructions to explicitly classify bereavement, medical/hospital treatment, job loss, and payment-difficulty statements on an active account as `collections_action`, ensuring vulnerable accounts reach `treatment_agent` and `CR-006` specialist escalation.

---

## Failure 4 — DeepEval `HallucinationMetric` False Positives Due to Omitted MCP Account Context

- **Observed Symptom:** In the baseline `reports/eval_report.json`, `FaithfulnessMetric` scored `1.00` while `HallucinationMetric` scored `1.00` (flagged hallucination) on valid outreach drafts citing `$1250.00` and `XXXX-XXXX-1001`.
- **Trace / Log Evidence:**
  - Artifact: `logs/tool_calls.jsonl` (`tool_name: "get_account_summary"`, `account_id: "ACC-0001"`) and `reports/eval_report.json` (`case_id: "GS-01"`, `run_id: "a675b57e-adf2-4c06-a898-5799d5278f8d"`).
- **Root Cause:** `scripts/run_eval.py` passed only `retrieved_rules` (policy snippets) as `context` to `HallucinationMetric`, omitting the masked `account_view` returned by the MCP server.
- **Fix:** Updated `scripts/run_eval.py` to append the masked `account_view` summary to `retrieval_ctx` before scoring `HallucinationMetric`.
