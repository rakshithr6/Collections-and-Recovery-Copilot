"""Long-term cross-session semantic/fact memory backed by SQLite + LangGraph Store."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langgraph.store.memory import InMemoryStore

from src.config import settings


def _mask_sensitive(text: str) -> str:
    """Ensure raw account numbers, emails, or phone numbers are never stored in memory."""
    text = re.sub(r"\b\d{12,19}\b", "[REDACTED_ACCOUNT_NUM]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\+?\d[\d\-\s]{7,}\d", "[REDACTED_PHONE]", text)
    return text


class PersistentLongTermMemory:
    """SQLite-persisted cross-session fact store synced with LangGraph InMemoryStore."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or settings.long_term_db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.store = InMemoryStore()
        self._init_db()
        self._hydrate_store()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS long_term_facts (
                    account_id TEXT NOT NULL,
                    fact_key TEXT NOT NULL,
                    fact_value TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (account_id, fact_key)
                )
                """
            )
            conn.commit()

    def _hydrate_store(self) -> None:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT account_id, fact_key, fact_value, updated_at FROM long_term_facts"
            ).fetchall()
        for account_id, key, val, updated_at in rows:
            self.store.put(
                ("accounts", account_id),
                key,
                {
                    "key": key,
                    "value": val,
                    "source": "untrusted_customer_history",
                    "updated_at": updated_at,
                },
            )

    def remember_fact(self, account_id: str, key: str, value: str) -> dict[str, Any]:
        """Persist a masked durable fact for an account across sessions."""
        masked_val = _mask_sensitive(value.strip())
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO long_term_facts (account_id, fact_key, fact_value, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(account_id, fact_key) DO UPDATE SET
                    fact_value = excluded.fact_value,
                    updated_at = excluded.updated_at
                """,
                (account_id, key, masked_val, now),
            )
            conn.commit()
        record = {
            "key": key,
            "value": masked_val,
            "source": "untrusted_customer_history",
            "updated_at": now,
        }
        self.store.put(("accounts", account_id), key, record)
        return record

    def recall_facts(self, account_id: str, query: str | None = None) -> list[dict[str, Any]]:
        """Recall all stored facts for an account (optionally filtered by keyword)."""
        items = self.store.search(("accounts", account_id))
        facts = [dict(item.value) for item in items]
        if query:
            q = query.lower()
            matched = [f for f in facts if q in f["key"].lower() or q in f["value"].lower()]
            return matched or facts
        return facts

    def clear_account(self, account_id: str) -> None:
        """Delete stored facts for an account (used in deterministic tests)."""
        with self._connect() as conn:
            conn.execute("DELETE FROM long_term_facts WHERE account_id = ?", (account_id,))
            conn.commit()
        self.store = InMemoryStore()
        self._hydrate_store()


def extract_and_store_durable_facts(account_id: str, message: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Extract simple durable preferences/promises from customer text and persist them."""
    ltm = PersistentLongTermMemory(db_path=db_path)
    lowered = message.lower()
    stored: list[dict[str, Any]] = []
    if "prefer email" in lowered or "prefers email" in lowered or "email only" in lowered:
        stored.append(ltm.remember_fact(account_id, "preferred_channel", "Customer prefers email communication"))
    if "call back" in lowered or "callback" in lowered or "friday" in lowered:
        stored.append(ltm.remember_fact(account_id, "callback_promise", f"Customer note: {message[:120]}"))
    if "job" in lowered or "medical" in lowered or "flood" in lowered:
        stored.append(ltm.remember_fact(account_id, "hardship_context", f"Reported hardship: {message[:120]}"))
    return stored
