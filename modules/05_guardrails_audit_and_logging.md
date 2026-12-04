# Module 05 — Guardrails, Audit Trail & Tool Logging

## Goal
Harden the graph's I/O boundaries with Presidio/LLM Guard, wire machine-generated tool-call logging and consequential-action audit trails, and mask all PII before any log or output.

## Files to Create
- `src/tools/logging_middleware.py` (decorator/wrapper on RAG + MCP tools -> `logs/tool_calls.jsonl` with masked args/results)
- `src/observability/audit.py` (audit middleware -> `logs/agent_actions.jsonl` for treatment, veto, approval, refusal, escalation, memory writes)
- `src/guardrails/pii.py` (Presidio + regex fallback PII masker)
- `src/guardrails/input_guard.py` (injection detection, cross-customer access block, length/format validation)
- `src/guardrails/output_guard.py` (PII redaction, prohibited-language check, third-party disclosure block)
- Wire `input_guard` and `output_guard` into `src/graph.py`

## Tests & Verification
1. Run injection & cross-customer accounts (`ACC-0007` probe): refused cleanly, logged in `logs/agent_actions.jsonl`.
2. Inspect `logs/tool_calls.jsonl` and `logs/agent_actions.jsonl`: zero plaintext account numbers, phones, or emails; tool names match code.
