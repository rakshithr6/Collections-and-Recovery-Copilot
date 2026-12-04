# Regulatory Compliance Mapping

| Framework | Obligation | How Addressed in System | Committed Evidence Artifact |
|---|---|---|---|
| **EU AI Act** | Human oversight for high-risk financial decisions (Art. 14) | Over-threshold settlements/escalations pause at `approval_gate_node` via LangGraph `interrupt()`; outreach is never auto-sent (`CR-010`) | `src/graph.py`, `src/agents/treatment.py`, `logs/agent_actions.jsonl` |
| **EU AI Act** | Record-keeping & automatic logging (Art. 12) | Every tool call, MCP call, guardrail block, and treatment/approval decision is logged with timestamps and `run_id` | `src/tools/logging_middleware.py`, `src/observability/audit.py`, `logs/tool_calls.jsonl`, `logs/agent_actions.jsonl`, `traces/phoenix_spans.parquet` |
| **EU AI Act** | Transparency & instructions for use (Art. 13) | Documented model capabilities, synthetic data scope, limitations, and failure modes | `docs/model-card.md`, `docs/failure-analysis.md`, `README.md` |
| **NIST AI RMF** | Govern & Map (risk categorization & policy alignment) | Structured risk register + deterministic policy veto (`apply_policy_veto`) enforcing `CR-001`–`CR-006` | `docs/risk-register.md`, `src/agents/treatment.py`, `data/policy_corpus/` |
| **NIST AI RMF** | Measure (observability, evaluation, robustness testing) | Arize Phoenix golden signals, DeepEval LLM-as-judge, routing/loop/contract/memory pytest suites | `reports/golden_signals.json`, `reports/eval_report.json`, `tests/test_routing.py`, `tests/test_loops.py`, `tests/test_tool_contracts.py` |
| **NIST AI RMF** | Manage (guardrails & incident analysis) | Input/output guardrails, untrusted-text quarantine, evidence-linked failure analysis | `src/guardrails/input_guard.py`, `src/guardrails/output_guard.py`, `src/context/quarantine.py`, `docs/failure-analysis.md` |
| **India DPDP Act** | Data minimisation & purpose limitation | Agents receive minimal isolated state (`isolate_worker_context`) and masked account views (`XXXX-XXXX-XXXX`) | `src/context/isolate.py`, `mcp_server/server.py`, `src/guardrails/pii.py` |
| **India DPDP Act** | Reasonable security safeguards against leaks | Cross-customer isolation, PII redaction in logs and long-term memory, `.gitignore` secrets hygiene | `src/memory/long_term.py`, `src/guardrails/output_guard.py`, `.gitignore`, `.env.example` |
