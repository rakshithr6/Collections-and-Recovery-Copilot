# Collections & Recovery Copilot (`BC-AAIE-HACK-04`)

An observable, cost-governed, guardrail-hardened **LangGraph multi-agent copilot** for banking collections & recovery, built with **Google Gemini (Vertex AI / Gemini API)**, **MCP**, **Chroma RAG**, **Arize Phoenix**, **DeepEval**, and **Presidio / LLM Guard**.

> **Status:** Initialized repository & modular build plan. Implementation proceeds module-by-module in `modules/`.

---

## Architecture Overview

- **Orchestration (`src/graph.py`, `src/agents/`):** Typed LangGraph `StateGraph` with supervisor routing, specialized workers (intent, segmentation, conduct-policy retrieval, treatment selection with deterministic Python policy veto, outreach drafting), `AsyncSqliteSaver` checkpointing, and `interrupt()` human-in-the-loop approval for over-threshold settlements/write-offs.
- **Interoperability (`mcp_server/`, `src/tools/mcp_client.py`):** Custom stdio MCP server consumed via `langchain-mcp-adapters`.
- **Agentic RAG (`src/tools/rag_tool.py`, `data/policy_corpus/`):** Local `Chroma` + `sentence-transformers` retrieval-in-the-loop over synthetic conduct policies.
- **Context & Memory (`src/context/`, `src/memory/`):** Write/Select/Compress/Isolate, summarization middleware, untrusted-input quarantine, and cross-session tiered memory.
- **Security & Audit (`src/guardrails/`, `src/observability/audit.py`):** Input/output guardrails, Presidio PII masking, machine-generated tool & audit logs (`logs/`).
- **Observability & Evaluation (`src/observability/tracing.py`, `scripts/`):** Arize Phoenix + OpenInference tracing (`traces/phoenix_spans.parquet`), golden signals (`reports/golden_signals.json`), DeepEval Gemini-judge evaluation (`reports/eval_report.json`), and citation-gated governance docs (`docs/`).

---

## Prerequisites & Setup

- **Python:** 3.11+
- **LLM Access:** Google Gemini via either:
  - Vertex AI Service Account JSON (`GOOGLE_APPLICATION_CREDENTIALS` + `GOOGLE_GENAI_USE_VERTEXAI=true` + `GOOGLE_CLOUD_PROJECT`), **or**
  - Gemini Developer API (`GOOGLE_API_KEY`)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill in credentials in .env
```

---

## Runbook (Populated as Modules Complete)

1. **Command 1 — Run the copilot:** `python -m src.cli run --account ACC-0001` *(available after Module 03)*
2. **Command 2 — Regenerate traces, eval & reports:** `python scripts/regenerate_evidence.py` *(available after Module 06)*
3. **Run tests:** `pytest`
4. **Verify doc citations:** `python scripts/check_citations.py` *(available after Module 07)*

---

## Repository Guides

- [BUILD_PLAN.md](BUILD_PLAN.md) — Master specification & rubric traceability
- [modules/README.md](modules/README.md) — 7-module incremental build plan
- [external_documentation/](external_documentation/) — Stack references & downloaded upstream docs
