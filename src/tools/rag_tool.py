"""Agentic RAG tool over the synthetic collections conduct-policy corpus."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import chromadb
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

from src.config import settings

COLLECTION_NAME = "collections_conduct_policy"


class PolicySearchInput(BaseModel):
    query: str = Field(min_length=1, description="Natural-language query about collections conduct rules.")
    k: int = Field(default=4, ge=1, le=10, description="Maximum number of policy rules to return.")


@lru_cache(maxsize=1)
def _get_embedder() -> SentenceTransformer:
    return SentenceTransformer(settings.embedding_model)


@lru_cache(maxsize=1)
def _get_collection():
    client = chromadb.PersistentClient(path=str(settings.chroma_persist_dir))
    try:
        col = client.get_collection(name=COLLECTION_NAME)
        if col.count() > 0:
            return col
    except Exception:
        pass

    from scripts.build_vector_store import build_index

    build_index(force=False, client=client)
    return client.get_collection(name=COLLECTION_NAME)


def search_conduct_policy_raw(query: str, k: int = 4) -> list[dict[str, Any]]:
    """Query local Chroma policy corpus and return ranked rule snippets with similarity scores."""
    validated = PolicySearchInput(query=query.strip(), k=k)
    embedder = _get_embedder()
    collection = _get_collection()

    query_vec = embedder.encode([validated.query], normalize_embeddings=True).tolist()
    results = collection.query(
        query_embeddings=query_vec,
        n_results=validated.k,
        include=["documents", "metadatas", "distances"],
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    hits: list[dict[str, Any]] = []
    for doc, meta, dist in zip(docs, metas, dists):
        similarity = round(max(0.0, 1.0 - float(dist)), 4)
        hits.append(
            {
                "rule_id": meta.get("rule_id", "UNKNOWN"),
                "title": meta.get("title", ""),
                "snippet": doc.strip(),
                "score": similarity,
                "source": meta.get("source", ""),
            }
        )
    return hits


@tool("search_conduct_policy", args_schema=PolicySearchInput)
def search_conduct_policy(query: str, k: int = 4) -> list[dict[str, Any]]:
    """Search the synthetic collections conduct-policy corpus and return matching rule_id snippets."""
    return search_conduct_policy_raw(query=query, k=k)
