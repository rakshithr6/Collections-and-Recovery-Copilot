# Module 02 — Agentic RAG & Custom MCP Server

## Goal
Build and independently verify the two data-access/retrieval layers: local Chroma RAG over the policy corpus and the stdio MCP server consumed via `langchain-mcp-adapters`.

## Files to Create
- `scripts/build_vector_store.py` (chunks `data/policy_corpus/*.md`, embeds with `all-MiniLM-L6-v2`, persists to `data/chroma_db/`)
- `src/tools/rag_tool.py` (`search_conduct_policy(query: str, k: int) -> list[dict]` returning `{rule_id, title, snippet, score}`)
- `mcp_server/__init__.py`, `mcp_server/server.py` (FastMCP stdio server with `get_account_summary`, `get_payment_history`, `check_contact_eligibility` tools + `policy://thresholds` resource)
- `src/tools/mcp_client.py` (`MultiServerMCPClient` stdio loader + transcript logger writing `logs/mcp_transcript.jsonl`)
- `tests/test_tool_contracts.py` (input/output schema + error-path tests for RAG and every MCP tool)

## Tests & Verification
1. `python scripts/build_vector_store.py` indexes all policy docs cleanly.
2. Standalone MCP smoke script calls all 3 tools + reads `policy://thresholds` and appends to `logs/mcp_transcript.jsonl`.
3. `pytest tests/test_tool_contracts.py` passes (including unknown `account_id` and empty query error paths).
