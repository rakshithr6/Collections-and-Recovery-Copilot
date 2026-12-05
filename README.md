# Collections & Recovery Copilot (`BC-AAIE-HACK-04`)

An observable, cost-governed, guardrail-hardened **LangGraph multi-agent copilot** for banking collections & recovery, built with **Google Gemini (Vertex AI / Gemini API)**, **MCP (stdio)**, **Chroma Agentic RAG**, **Arize Phoenix**, **DeepEval**, and **Microsoft Presidio**.

---

## 1. Prerequisites & Setup

- **Python:** 3.11+ (tested on Python 3.14.5; 3.11–3.13 supported without Python 3.14 C-extension teardown warnings)
- **LLM Access:** Google Gemini via either:
  - Vertex AI Service Account JSON (`GOOGLE_APPLICATION_CREDENTIALS` + `GOOGLE_GENAI_USE_VERTEXAI=true` + `GOOGLE_CLOUD_PROJECT` + `GOOGLE_CLOUD_LOCATION=global`), **or**
  - Gemini Developer API (`GOOGLE_API_KEY`)

```bash
pip install -r requirements.txt
cp .env.example .env
# Configure credentials in .env (do not commit .env or service_account_key.json)
```

Build the local Chroma policy index (also auto-runs on first use; the first run downloads `sentence-transformers/all-MiniLM-L6-v2`):
```bash
python3 scripts/build_vector_store.py
```
*(Optional: regenerate synthetic accounts/policies with `python3 scripts/generate_synthetic_data.py`.)*

---

## 2. Reproducible Runbook

### Command 1 — Run the Copilot End-to-End
```bash
python3 -m src.cli run --account ACC-0001
```
- Supports `--session <id>` and `--message "<custom text>"`.
- Over-threshold settlements/escalations (`>$5,000`) pause at `approval_gate` via LangGraph `interrupt()` and prompt for `approve`/`reject`.
- Multi-turn interactive mode: `python3 -m src.cli chat --account ACC-0001`.

### Command 2 — Regenerate Traces, Evaluation & Golden Signals
```bash
python3 scripts/regenerate_evidence.py
```
This launches Arize Phoenix (`http://localhost:6006`), runs all 20 cases in [data/golden_set/golden_set.json](data/golden_set/golden_set.json) through the real LangGraph pipeline, scores them with DeepEval (`gemini-3.5-flash-lite` judge), and regenerates:
- `traces/phoenix_spans.parquet`
- `reports/eval_report.json`
- `reports/dashboard_data.csv`
- `reports/golden_signals.json`

### Run Agent Tests & Citation Verification
```bash
python3 -m pytest -v
python3 scripts/check_citations.py
```

### Bonus — Async FastAPI Streaming Server (`src/api/app.py`)
```bash
python3 -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
# Stream SSE updates:
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"account_id":"ACC-0001","message":"Can you send me a payment reminder?"}'
```

---

## 3. Architecture Summary

- **Graph & Agents ([src/graph.py](src/graph.py), [src/agents/](src/agents/)):** Typed `CopilotState` with Pydantic structured outputs at every node boundary, supervisor routing (`route_next`), `AsyncSqliteSaver` checkpointing, `interrupt()` approval gate, and deterministic Python policy veto (`apply_policy_veto`) enforcing `CR-001`–`CR-006`.
- **Custom MCP Server ([mcp_server/server.py](mcp_server/server.py), [src/tools/mcp_client.py](src/tools/mcp_client.py)):** Stdio server with 3 masked tools (`get_account_summary`, `get_payment_history`, `check_contact_eligibility`) + `policy://thresholds` resource consumed via `langchain-mcp-adapters`.
- **Agentic RAG ([src/tools/rag_tool.py](src/tools/rag_tool.py)):** Local `Chroma` + `all-MiniLM-L6-v2` retrieval-in-the-loop with query rewriting over [data/policy_corpus/](data/policy_corpus/).
- **Memory (`src/memory/`):** Short-term (`AsyncSqliteSaver`) + long-term cross-session SQLite store (`PersistentLongTermMemory` + `InMemoryStore`; documented deviation from `langmem` to avoid unused provider dependencies).
- **Red-Team & Resilience (`scripts/run_redteam.py`, `src/resilience.py`):** 20/20 adversarial probes blocked (`reports/redteam_results.json`), plus `safe_ainvoke` timeouts, retries, and graceful escalation on LLM/tool failure (`tests/test_resilience.py`).
- **Guardrails & Audit ([src/guardrails/](src/guardrails/), [src/observability/](src/observability/)):** Presidio PII redaction, prompt-injection & cross-customer blocks, and machine-generated tool/audit logs.

---

## 4. Evidence Artifacts & Producing Code

| Artifact | Produced By | Purpose |
|---|---|---|
| `traces/phoenix_spans.parquet` | `scripts/export_traces.py` | OpenInference/OTel spans across agents & tools |
| `traces/phoenix_spans_baseline.parquet` | Baseline run snapshot | Pre-fix failure spans cited in `docs/failure-analysis.md` |
| `logs/tool_calls.jsonl` | `src/tools/logging_middleware.py` | Masked tool-call log (RAG + MCP) |
| `logs/agent_actions.jsonl` | `src/observability/audit.py` | Consequential-action audit trail |
| `logs/mcp_transcript.jsonl` | `src/tools/mcp_client.py` | MCP stdio request/response transcript |
| `logs/memory_test.log` | `tests/test_memory_persistence.py` | Cross-session memory recall proof |
| `reports/eval_report.json` | `scripts/run_eval.py` | DeepEval + accuracy evaluation over 20 cases |
| `reports/golden_signals.json` | `scripts/golden_signals.py` | p50/p95 latencies, tokens, USD cost, accuracy |
| `reports/dashboard_data.csv` | `scripts/dashboard_data.py` | Underlying Phoenix span data for dashboard |
| `reports/dashboard.png` | Phoenix UI (`localhost:6006`) | Latency/cost/token dashboard screenshot |
| `docs/failure-analysis.md` | Real trace inspection | ≥3 real failures with `trace_id`/`span_id`, root cause & fix |
| `docs/risk-register.md`, `model-card.md`, `compliance.md`, `output-risk.md` | Governance pack | Citation-gated risk, model, EU AI Act/NIST/DPDP docs |
