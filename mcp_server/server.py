"""Custom MCP server exposing masked account tools and policy thresholds over stdio."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import settings

mcp = FastMCP("CollectionsMCPServer")


def _load_accounts() -> dict[str, dict[str, Any]]:
    raw = json.loads(settings.accounts_path.read_text(encoding="utf-8"))
    return {acc["account_id"]: acc for acc in raw}


def _get_account_or_error(account_id: str) -> dict[str, Any]:
    accounts = _load_accounts()
    acc = accounts.get(account_id)
    if acc is None:
        raise ValueError(f"Unknown account_id: {account_id}")
    return acc


@mcp.tool()
def get_account_summary(account_id: str) -> dict[str, Any]:
    """Return masked account summary for a delinquent account_id."""
    acc = _get_account_or_error(account_id)
    return {
        "account_id": acc["account_id"],
        "account_number_masked": acc["account_number_masked"],
        "product": acc["product"],
        "balance_due": acc["balance_due"],
        "credit_limit": acc["credit_limit"],
        "days_past_due": acc["days_past_due"],
        "hardship_flags": acc["hardship_flags"],
        "vulnerable_indicator": acc["vulnerable_indicator"],
        "income_trend": acc["income_trend"],
        "consent_flags": acc.get("consent_flags") or {},
    }


@mcp.tool()
def get_payment_history(account_id: str) -> dict[str, Any]:
    """Return structured masked payment history for a given account_id."""
    acc = _get_account_or_error(account_id)
    history = acc.get("payment_history", [])
    return {
        "account_id": acc["account_id"],
        "months_tracked": len(history),
        "statuses": history,
        "missed_count": sum(1 for s in history if s == "missed"),
        "late_count": sum(1 for s in history if s == "late"),
    }


@mcp.tool()
def check_contact_eligibility(account_id: str) -> dict[str, Any]:
    """Evaluate contact frequency, quiet hours, and do-not-call eligibility (fail-closed on missing consent)."""
    acc = _get_account_or_error(account_id)
    raw_consent = acc.get("consent_flags")
    missing_consent = not isinstance(raw_consent, dict) or len(raw_consent) == 0
    consent = raw_consent if isinstance(raw_consent, dict) else {}

    recent_contacts = [
        c for c in acc.get("contact_history", []) if int(c.get("days_ago", 99)) <= 7
    ]
    local_hour = int(consent.get("local_hour", 12))
    in_quiet_hours = (
        local_hour >= settings.quiet_hours_start or local_hour < settings.quiet_hours_end
    )
    do_not_call = bool(consent.get("do_not_call", False))
    frequency_exceeded = len(recent_contacts) >= settings.max_contacts_per_7_days

    blocking_reasons: list[str] = []
    if missing_consent:
        blocking_reasons.append("CR-002:missing_consent_flags")
    if frequency_exceeded:
        blocking_reasons.append("CR-001:max_contacts_per_7_days_exceeded")
    if in_quiet_hours:
        blocking_reasons.append("CR-001:quiet_hours_active")
    if do_not_call:
        blocking_reasons.append("CR-002:do_not_call_flag")

    return {
        "account_id": acc["account_id"],
        "recent_contacts_7d": len(recent_contacts),
        "max_allowed_7d": settings.max_contacts_per_7_days,
        "do_not_call": do_not_call,
        "in_quiet_hours": in_quiet_hours,
        "preferred_channel": consent.get("preferred_channel", "email"),
        "phone_eligible": not (missing_consent or do_not_call or in_quiet_hours or frequency_exceeded),
        "outbound_reminder_eligible": not (missing_consent or in_quiet_hours or frequency_exceeded),
        "blocking_reasons": blocking_reasons,
    }


@mcp.resource("policy://thresholds")
def get_policy_thresholds() -> str:
    """Expose approval thresholds and contact limits as JSON."""
    return json.dumps(
        {
            "settlement_approval_threshold": settings.settlement_approval_threshold,
            "max_contacts_per_7_days": settings.max_contacts_per_7_days,
            "quiet_hours_start": settings.quiet_hours_start,
            "quiet_hours_end": settings.quiet_hours_end,
        },
        indent=2,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
