"""Build a deterministic local Chroma vector store over the synthetic conduct policy corpus."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import settings

COLLECTION_NAME = "collections_conduct_policy"


def _parse_policy_markdown(path: Path) -> tuple[dict[str, str], str]:
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {"source": path.name}
    body = raw
    match = re.match(r"^---\n(.*?)\n---\n+(.*)$", raw, flags=re.DOTALL)
    if match:
        front_matter, body = match.group(1), match.group(2)
        for line in front_matter.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()
    return meta, body.strip()


def build_vector_store() -> int:
    """Index all markdown policy documents into Chroma with local SentenceTransformer embeddings."""
    policy_files = sorted(settings.policy_corpus_dir.glob("*.md"))
    if not policy_files:
        raise FileNotFoundError(f"No policy markdown files found in {settings.policy_corpus_dir}")

    settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.chroma_persist_dir))
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    embedder = SentenceTransformer(settings.embedding_model)
    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, str]] = []

    for path in policy_files:
        meta, body = _parse_policy_markdown(path)
        rule_id = meta.get("rule_id", path.stem)
        ids.append(rule_id)
        documents.append(body)
        metadatas.append(meta)

    embeddings = embedder.encode(documents, normalize_embeddings=True).tolist()
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)
    return len(ids)


if __name__ == "__main__":
    count = build_vector_store()
    print(f"Indexed {count} policy documents into {settings.chroma_persist_dir} ({COLLECTION_NAME})")
