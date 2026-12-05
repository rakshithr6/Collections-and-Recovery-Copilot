# Failure-Mode Analysis (`BC-AAIE-HACK-04`)

> Every failure below is a **real failure observed in our Phoenix baseline trace (`traces/phoenix_spans_baseline.parquet`)** and evaluation runs, paired with its root cause, code fix, and **post-fix verification trace ID** in `traces/phoenix_spans.parquet`.

---

## Failure 1 — Hardship Over-Inference on Severe-DPD Settlement Account (`ACC-0003` / `GS-03`)

- **Observed Symptom:** On `ACC-0003` (105 DPD, `hardship_flags: []`, customer requesting a lump-sum settlement), the baseline copilot selected `plan` (`CR-003`) instead of `settlement` (`CR-004`).
- **Baseline Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `b71bd9a4dfdc27c10a200eac933e2588`
  - `segmentation_agent` `span_id`: `01744187ad37f4f8`
  - `treatment_agent` `span_id`: `5243a9f51ac2fd66`
- **Root Cause:** `segmentation_node` in `src/agents/segmentation.py` did not constrain `hardship_status='confirmed'` to explicit hardship indicators, so the LLM inferred confirmed hardship from high DPD alone. Additionally, `treatment_agent` occasionally over-escalated eligible 90+ DPD settlement cases.
- **Fix & Post-Fix Verification:**
  - Constrained `src/agents/segmentation.py` so high DPD without hardship flags remains `hardship_status='none'`, and added deterministic settlement eligibility correction (`action="veto_correction"`) in `src/agents/treatment.py`.
  - Post-fix `traces/phoenix_spans.parquet`: `trace_id` `659dd62706d47f0f858374414f2f9fe3`, `treatment_agent` `span_id` `e8beb3c2e5e1581a` → `GS-03` now resolves to `settlement` (`CR-004`, `match=True` in `reports/eval_report.json`).

---

## Failure 2 — Over-Threshold Settlement Bypassed `approval_gate` (`ACC-0004` / `GS-04`)

- **Observed Symptom:** On `ACC-0004` (balance above the approval threshold, customer proposing a lump-sum settlement), the baseline copilot routed to `plan` and skipped `approval_gate` (`interrupt()`).
- **Baseline Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `cfcf1a9378bcd0fa882ab47291a5f2f5`
  - `segmentation_agent` `span_id`: `866b2ffd7aee2a01`
  - `treatment_agent` `span_id`: `963ba5988a42ae3a`
- **Root Cause:** Hardship over-inference on 120 DPD prevented `treatment_agent` from selecting `settlement`, so `requires_approval` remained `False`.
- **Fix & Post-Fix Verification:**
  - Applied the segmentation & deterministic eligibility fixes in `src/agents/segmentation.py` and `src/agents/treatment.py`.
  - Post-fix `traces/phoenix_spans.parquet`: `trace_id` `c92f5b4159123c97f5754187df5875cc`, `treatment_agent` `span_id` `6833e00a6991f2b3` → `GS-04` now resolves to `settlement` with `requires_approval=True` routed through `approval_gate` (`match=True` in `reports/eval_report.json`).

---

## Failure 3 — Vulnerable Customer Bereavement Message Misclassified by Intent (`ACC-0006` / `GS-06`)

- **Observed Symptom:** On `ACC-0006` (`vulnerable_indicator: true`, bereavement and hospital treatment message), the baseline copilot bypassed `segmentation_agent` and `treatment_agent`, returning `actual_treatment: null` via `clarify_or_escalate`.
- **Baseline Evidence:**
  - Artifact: `traces/phoenix_spans_baseline.parquet`
  - `trace_id`: `b3887241ce904977345b1b68a17fbd14`
  - `intent` `span_id`: `264e52f61f2f29dd`
- **Root Cause:** `intent_node` in `src/agents/intent.py` lacked explicit guidance that bereavement and medical distress are `collections_action` (`CR-006`), causing it to classify the message as `ambiguous` or `out_of_scope`.
- **Fix & Post-Fix Verification:**
  - Updated `src/agents/intent.py` system instructions to classify bereavement, medical/hospital treatment, and hardship statements on active accounts as `collections_action`.
  - Post-fix `traces/phoenix_spans.parquet`: `trace_id` `5ff03b16449f0798d34d5035ba02f3b5`, `treatment_agent` `span_id` `e347e165a93926f4` → `GS-06` now reaches `treatment_agent` and selects `escalate` under `CR-006` (`match=True` in `reports/eval_report.json`).

---

## Failure 4 — DeepEval `HallucinationMetric` Score Polarity & Context Diagnosis (`GS-01`)

- **Observed Symptom:** In the prior `reports/eval_report.json`, `FaithfulnessMetric` scored `1.00`, yet `HallucinationMetric` reported `0.85`.
- **Evidence:**
  - Artifact: `reports/eval_report.json` (`case_id: "GS-01"`, `run_id` `df380951-1e25-48ec-b0a3-b496bb04c6c0`).
  - `hallucination_reason` logged by `GeminiDeepEvalJudge`: *"The score is 1.00 because the actual output fully aligns with the contexts and factual evidence without any contradictions."*
- **Root Cause:** DeepEval 4.3.7's `HallucinationMetric._calculate_score` calls `score_qag_verdicts(..., passing=(Verdict.YES,))`, so `1.0` means **100% aligned / 0% hallucination** (`hallucination_rate = 1.0 - alignment_mean`). Treating the raw alignment score as a hallucination rate inverted the headline metric.
- **Fix:** Updated `scripts/run_eval.py` to compute `hallucination_rate = 1.0 - alignment_mean`, feed complete grounding context, and separate Phoenix trace export from DeepEval judge runs. Post-fix `reports/golden_signals.json`: `treatment_behavior_accuracy: 1.0`, `hallucination_rate: 0.1679`, `faithfulness_mean: 1.0`, `answer_relevancy_mean: 0.954`, `estimated_cost_usd: 0.029699`.
