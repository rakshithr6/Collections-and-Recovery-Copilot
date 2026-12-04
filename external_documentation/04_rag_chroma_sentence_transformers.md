# Agentic RAG: Chroma + Sentence-Transformers (Local)

> Reference for `chromadb`, `sentence-transformers`, and retrieval-in-the-loop.

## 1. Local Embeddings & Vector Store
- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` (local, ~80MB, fast CPU inference, 384 dims, zero API cost).
- **Vector store:** `chromadb` (`PersistentClient(path="data/chroma_db")`).
- **Build script:** `scripts/build_vector_store.py` reads `data/policy_corpus/*.md`, parses front-matter (`rule_id`, `title`, `version`), chunks cleanly, and upserts with deterministic IDs.

## 2. Agentic RAG Tool (`src/tools/rag_tool.py`)
Signature:
```python
def search_conduct_policy(query: str, k: int = 4) -> list[dict]:
    """Search synthetic collections conduct policy corpus.
    Returns list of {rule_id, title, snippet, score}.
    """
```

**Retrieval-in-the-loop pattern (`conduct_retrieval_agent`):**
1. Agent formulates initial query from `account_view` + `segment` (e.g. `"hardship plan eligibility contact frequency limits"`).
2. Calls `search_conduct_policy(query, k=4)`.
3. Inspects returned `score` / relevance. If top score is below threshold or misses key rule categories, the agent **rewrites the query** and re-queries (bounded to max 2–3 iterations).
4. Outputs `retrieved_rules` with `rule_id` citations used by `treatment_agent`.
