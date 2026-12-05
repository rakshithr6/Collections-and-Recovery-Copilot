"""Audit middleware recording consequential agent actions to logs/agent_actions.jsonl."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from src.config import ROOT_DIR
from src.guardrails.pii import mask_amounts_obj

AUDIT_LOG_PATH = ROOT_DIR / "logs" / "agent_actions.jsonl"


def record_audit_event(
    actor: str,
    action: str,
    decision: str,
    tool: str | None = None,
    run_id: str = "",
    account_id: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    """Append a masked consequential-action audit event to logs/agent_actions.jsonl."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "actor": actor,
        "action": action,
        "tool": tool,
        "decision": mask_amounts_obj(decision),
        "account_id": account_id,
        "run_id": run_id,
        "metadata": mask_amounts_obj(metadata or {}),
    }
    with AUDIT_LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, default=str) + "\n")
