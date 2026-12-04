# Modular Development Plan

We build the system in **7 sequential modules**, each ending with a runnable state, explicit tests, and a Git commit (on a feature branch or clean `main` milestones) so we never debug a giant monolith at once.

| Module | Guide | Key Outputs | Verification |
|---|---|---|---|
| **01** | [01_scaffold_and_data.md](01_scaffold_and_data.md) | Git + `.gitignore`, `requirements.txt`, `config.py`, synthetic accounts & policy corpus | LLM auth smoke test + deterministic data check |
| **02** | [02_rag_and_mcp.md](02_rag_and_mcp.md) | Chroma vector store, `rag_tool.py`, `mcp_server/`, `mcp_client.py` | `tests/test_tool_contracts.py` + MCP transcript check |
| **03** | [03_langgraph_core_and_agents.md](03_langgraph_core_and_agents.md) | `state.py`, 6 agents + deterministic veto, `graph.py`, `cli.py` | `tests/test_routing.py`, `tests/test_loops.py`, CLI end-to-end run |
| **04** | [04_context_and_memory.md](04_context_and_memory.md) | `src/context/*` (write/select/compress/isolate/summarize/quarantine), `src/memory/*` | `tests/test_memory_persistence.py` -> `logs/memory_test.log` |
| **05** | [05_guardrails_audit_and_logging.md](05_guardrails_audit_and_logging.md) | `logging_middleware.py`, `audit.py`, `src/guardrails/*` (Presidio + LLM Guard) | Injection/cross-customer/PII masking tests + log checks |
| **06** | [06_observability_and_evaluation.md](06_observability_and_evaluation.md) | Phoenix `tracing.py`, trace export, DeepEval harness, golden signals, dashboard | `regenerate_evidence.py` + `dashboard.png` |
| **07** | [07_failure_analysis_and_governance.md](07_failure_analysis_and_governance.md) | `failure-analysis.md`, governance pack (4 docs), `check_citations.py`, `README.md` | `check_citations.py` + full `pytest` + clean-clone test |

## Git Workflow
1. Initialize Git in Module 01 **only after** `.gitignore` is created (so `service_account_key.json` and `.env` are never committed).
2. Work on `dev` or per-module branches (`feat/mod-01-scaffold`, etc.) and merge to `main` once each module's tests pass.
3. Push to GitHub for safe backup during development, and push the final verified `main` to Virtusa GitLab for submission.
