# Module 06 — Arize Phoenix Observability, DeepEval & Golden Signals

## Goal
Instrument the run path with Arize Phoenix + OpenInference, export trace spans, run the DeepEval Gemini-judge evaluation over the golden set, and generate golden signals + dashboard artifacts.

## Files to Create
- `src/observability/tracing.py` (`init_tracing()` called in `cli.py` / runner; tags `run_id`, `session_id`, node/agent)
- `data/golden_set/golden_set.json` (20–30 golden cases covering all 10 scenarios)
- `scripts/export_traces.py` (`traces/phoenix_spans.parquet`)
- `scripts/run_eval.py` (DeepEval `DeepEvalBaseLLM` using `gemini-3.5-flash-lite` with throttling/retry -> `reports/eval_report.json`)
- `scripts/golden_signals.py` (Phoenix p50/p95 thinking/acting/tool latency, tokens, cost + DeepEval accuracy/hallucination -> `reports/golden_signals.json`)
- `scripts/dashboard_data.py` (`reports/dashboard_data.csv`)
- `scripts/regenerate_evidence.py` (single command regenerating traces, eval, golden signals, and dashboard CSV)

## Tests & Verification
1. `python scripts/regenerate_evidence.py` completes cleanly.
2. Verify `traces/phoenix_spans.parquet`, `reports/eval_report.json`, `reports/golden_signals.json`, and `reports/dashboard_data.csv` are non-empty and schema-valid.
3. Open `http://localhost:6006` and save screenshot to `reports/dashboard.png`.
