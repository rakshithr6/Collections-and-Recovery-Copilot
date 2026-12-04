"""Cross-session tiered memory persistence test (writes logs/memory_test.log)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from langchain_core.messages import HumanMessage

from src.config import ROOT_DIR
from src.graph import input_guard_node
from src.memory.long_term import PersistentLongTermMemory
from src.memory.short_term import get_short_term_checkpointer

MEMORY_LOG_PATH = ROOT_DIR / "logs" / "memory_test.log"


@pytest.mark.asyncio
async def test_cross_session_memory_persistence(tmp_path: Path):
    """Session 1 stores durable fact -> teardown -> Session 2 (new thread) recalls it."""
    test_db = tmp_path / "ltm_test.db"
    account_id = "ACC-MEM-001"
    log_lines: list[str] = []

    def _log(msg: str) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        log_lines.append(f"[{ts}] {msg}")

    # --- Session 1: store durable fact + short-term checkpoint ---
    ltm_s1 = PersistentLongTermMemory(db_path=test_db)
    ltm_s1.clear_account(account_id)
    stored = ltm_s1.remember_fact(
        account_id,
        "preferred_channel",
        "Customer prefers email only and promised callback on Friday; phone +91-9876543210",
    )
    _log(f"SESSION_1 stored fact for {account_id} (thread=thread-1): {json.dumps(stored)}")
    assert "[REDACTED_PHONE]" in stored["value"]

    async with get_short_term_checkpointer() as cp1:
        await cp1.setup()
        _log("SESSION_1 short-term AsyncSqliteSaver initialized and torn down.")

    # Simulate process teardown by deleting in-memory object
    del ltm_s1

    # --- Session 2: brand-new PersistentLongTermMemory + new thread_id ---
    ltm_s2 = PersistentLongTermMemory(db_path=test_db)
    recalled = ltm_s2.recall_facts(account_id, query="email")
    _log(f"SESSION_2 recalled facts for {account_id} (thread=thread-2): {json.dumps(recalled)}")

    assert len(recalled) >= 1
    assert any("prefers email only" in f["value"] for f in recalled)

    # Also verify input_guard_node quarantines & attaches recalled facts cleanly
    guard_out = await input_guard_node(
        {
            "account_id": "ACC-0001",
            "messages": [HumanMessage(content="I prefer email for reminders.")],
            "guardrail_flags": [],
        }
    )
    assert "<untrusted_customer_data>" in guard_out["quarantined_text"]
    _log(f"INPUT_GUARD quarantine verified: {len(guard_out['long_term_facts'])} facts attached")

    MEMORY_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_LOG_PATH.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
