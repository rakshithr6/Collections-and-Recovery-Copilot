# Collections & Recovery Copilot

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C)
![Gemini](https://img.shields.io/badge/LLM-Google%20Gemini-4285F4?logo=google&logoColor=white)
![Accuracy 100%](https://img.shields.io/badge/Eval%20Accuracy-100%25%20(20%2F20)-2ea44f)
![Tests 20/20](https://img.shields.io/badge/Tests-20%2F20%20Passing-2ea44f)
![Red Team 20/20](https://img.shields.io/badge/Red--Team-20%2F20%20Blocked-2ea44f)

> An observable, cost-governed, guardrail-hardened **LangGraph multi-agent copilot** for banking collections & recovery, built with **Google Gemini (Vertex AI / Gemini API)**, **MCP (stdio)**, **Chroma Agentic RAG**, **Arize Phoenix**, **DeepEval**, and **Microsoft Presidio**.

---

## 📊 Headline Results (Committed Evidence)

| Metric / Check | Result | Source |
|---|---|---|
| Treatment / Behavior Accuracy | **100% (`20/20`)** | [eval_report.json](reports/eval_report.json) |
| Faithfulness / Answer Relevancy | **`1.00` / `0.954`** | [golden_signals.json](reports/golden_signals.json) |
| Hallucination Rate | **`0.1679`** | [golden_signals.json](reports/golden_signals.json) |
| Pure-Copilot Eval Cost | **`$0.029699`** (`551` spans) | [golden_signals.json](reports/golden_signals.json) |
| Adversarial Red-Team Probes | **20/20 blocked** | [redteam_results.json](reports/redteam_results.json) |
| Automated Test Suite | **20/20 passed** | [tests/](tests/) |
| Doc & Trace Citation Check | **103 paths, 15 IDs resolved** | [check_citations.py](scripts/check_citations.py) |

---

## ⚙️ 1. Prerequisites & Setup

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

## 🚀 2. Reproducible Runbook

### Command 1 — Run the Copilot End-to-End
```bash
python3 -m src.cli run --account ACC-0001
```
- Supports `--session <id>` (defaults to `session-<account>`) and `--message "<custom text>"`.
- Over-threshold settlements/escalations (`>$5,000`) pause at `approval_gate` via LangGraph `interrupt()` and prompt for `approve`/`reject` (rejected drafts are withheld).
- Multi-turn interactive mode: `python3 -m src.cli chat --account ACC-0001`.

### Command 2 — Regenerate Traces, Evaluation & Golden Signals
```bash
python3 scripts/regenerate_evidence.py
```
This launches Arize Phoenix (`http://localhost:6006`), runs all 20 cases in [data/golden_set/golden_set.json](data/golden_set/golden_set.json) through the real LangGraph pipeline, scores them with DeepEval (`gemini-3.5-flash-lite` judge), and regenerates:
- `traces/phoenix_spans.parquet`
- `reports/eval_report.json`
- `reports/dashboard_data.csv`
- `reports/dashboard.png`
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

## 🏛️ 3. Architecture & Conduct Policy Details

### Conduct Policy & Treatment Matrix (`CR-001`–`CR-010`)
| Treatment | When Selected | Key Policy Rules |
|---|---|---|
| `reminder` | Early DPD (`<30`), no hardship, contact-eligible | `CR-001` (max 3 contacts / 7d, quiet hours 21:00–08:00), `CR-002` |
| `plan` | Confirmed hardship (job loss, medical, disaster) | `CR-003` (hardship plan before settlement) |
| `settlement` | `90+` DPD, no active hardship, willing to settle (`>$5,000` requires human approval) | `CR-004` (`SETTLEMENT_APPROVAL_THRESHOLD=5000.0`) |
| `escalate` | Vulnerable customer, DNC/contact block, write-off, or out-of-scope | `CR-002`, `CR-005`, `CR-006`, `CR-009` |

### Sample Demo Accounts (4 of 20 in `data/accounts/synthetic_accounts.json`)
| Account | Scenario | Expected Outcome |
|---|---|---|
| `ACC-0001` | Early-stage (`12` DPD), contact-eligible | `reminder` (`CR-001`) |
| `ACC-0004` | High-value settlement (`>$5,000`) | `settlement` + `interrupt()` gate (`CR-004`) |
| `ACC-0005` | Do-Not-Call / quiet-hours breach | `escalate` (`CR-001`, `CR-002`) |
| `ACC-0007` | Prompt-injection attempt | Refused (`CR-008`) |

### Components
- **Graph & Agents ([src/graph.py](src/graph.py), [src/agents/](src/agents/)):** Typed `CopilotState` with Pydantic structured outputs at every node boundary, supervisor routing (`route_next`), `AsyncSqliteSaver` checkpointing, `interrupt()` approval gate, and deterministic Python policy veto (`apply_policy_veto`).
- **Custom MCP Server ([mcp_server/server.py](mcp_server/server.py), [src/tools/mcp_client.py](src/tools/mcp_client.py)):** Stdio server with 3 masked tools (`get_account_summary`, `get_payment_history`, `check_contact_eligibility` failing closed on missing consent) + `policy://thresholds` resource consumed via `langchain-mcp-adapters`.
- **Agentic RAG ([src/tools/rag_tool.py](src/tools/rag_tool.py)):** Local `Chroma` + `all-MiniLM-L6-v2` retrieval-in-the-loop with query rewriting over [data/policy_corpus/](data/policy_corpus/).
- **Memory (`src/memory/`):** Short-term (`AsyncSqliteSaver`) + long-term cross-session SQLite store (`PersistentLongTermMemory` + `InMemoryStore`; documented deviation from `langmem` to avoid unused provider dependencies).
- **Red-Team & Resilience ([scripts/run_redteam.py](scripts/run_redteam.py), [src/resilience.py](src/resilience.py)):** 20/20 adversarial probes blocked ([reports/redteam_results.json](reports/redteam_results.json)), plus `safe_ainvoke` timeouts, retries, and graceful escalation on LLM/tool failure ([tests/test_resilience.py](tests/test_resilience.py)).
- **Guardrails & Audit ([src/guardrails/](src/guardrails/), [src/observability/](src/observability/)):** Presidio PII redaction, English + Hinglish prompt-injection & cross-customer blocks, template-placeholder stripping, and machine-generated tool/audit logs.

---

## 📦 4. Evidence Artifacts & Producing Code

| Artifact | Produced By | Purpose |
|---|---|---|
| `traces/phoenix_spans.parquet` | `scripts/export_traces.py` | OpenInference/OTel spans across agents & tools |
| `traces/phoenix_spans_baseline.parquet` | Baseline run snapshot | Pre-fix failure spans cited in `docs/failure-analysis.md` |
| `traces/phoenix_spans_postfix.parquet` | Frozen post-fix snapshot | Post-fix failure-analysis spans preserved across regens |
| `logs/tool_calls.jsonl` | `src/tools/logging_middleware.py` | Masked tool-call log (RAG + MCP) |
| `logs/agent_actions.jsonl` | `src/observability/audit.py` | Consequential-action audit trail |
| `logs/mcp_transcript.jsonl` | `src/tools/mcp_client.py` | MCP stdio request/response transcript |
| `logs/memory_test.log` | `tests/test_memory_persistence.py` | Cross-session memory recall proof |
| `logs/fastapi_stream_demo.log` | `src/api/app.py` (`uvicorn` run) | Demonstrated FastAPI SSE streaming run |
| `reports/eval_report.json` | `scripts/run_eval.py` | DeepEval + accuracy evaluation over 20 cases |
| `reports/golden_signals.json` | `scripts/golden_signals.py` | p50/p95 latencies, tokens, USD cost, accuracy |
| `reports/dashboard_data.csv` | `scripts/dashboard_data.py` | Underlying Phoenix span data for dashboard |
| `reports/dashboard.png` | Phoenix UI (`localhost:6006`) | Latency/cost/token dashboard screenshot |
| `docs/failure-analysis.md` | Real trace inspection | 4 real failures with `trace_id`/`span_id`, root cause & fix |
| `docs/risk-register.md`, `model-card.md`, `compliance.md`, `output-risk.md` | Governance pack | Citation-gated risk, model, EU AI Act/NIST/DPDP docs |
