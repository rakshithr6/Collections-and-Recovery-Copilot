"""Contract tests for Agentic RAG and custom MCP tools (schema + error paths)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.tools.mcp_client import load_mcp_tools_with_logging, read_policy_thresholds_resource
from src.tools.rag_tool import search_conduct_policy_raw


def test_rag_tool_returns_ranked_schema():
    hits = search_conduct_policy_raw("hardship plan eligibility", k=3)
    assert isinstance(hits, list)
    assert 1 <= len(hits) <= 3
    first = hits[0]
    assert set(first.keys()) == {"rule_id", "title", "snippet", "score", "source"}
    assert first["rule_id"].startswith("CR-")
    assert 0.0 <= first["score"] <= 1.0


def test_rag_tool_empty_query_error_path():
    with pytest.raises(ValidationError):
        search_conduct_policy_raw("   ", k=3)


@pytest.mark.asyncio
async def test_mcp_tools_and_resource_contracts():
    tools = {t.name: t for t in await load_mcp_tools_with_logging()}
    assert {"get_account_summary", "get_payment_history", "check_contact_eligibility"}.issubset(
        tools.keys()
    )

    summary = await tools["get_account_summary"].ainvoke({"account_id": "ACC-0001"})
    assert summary["account_id"] == "ACC-0001"
    assert "XXXX-XXXX-" in summary["account_number_masked"]

    history = await tools["get_payment_history"].ainvoke({"account_id": "ACC-0001"})
    assert history["account_id"] == "ACC-0001"
    assert isinstance(history["statuses"], list)

    elig = await tools["check_contact_eligibility"].ainvoke({"account_id": "ACC-0005"})
    assert elig["do_not_call"] is True
    assert elig["phone_eligible"] is False
    assert len(elig["blocking_reasons"]) >= 1

    thresholds = await read_policy_thresholds_resource()
    assert "settlement_approval_threshold" in thresholds

    with pytest.raises(Exception):
        await tools["get_account_summary"].ainvoke({"account_id": "ACC-UNKNOWN"})


def test_missing_consent_flags_fails_closed(monkeypatch):
    """Accounts missing or having empty consent_flags must fail closed (CR-002)."""
    from mcp_server import server as mcp_srv

    fake_accounts = {
        "ACC-NOCONSENT": {
            "account_id": "ACC-NOCONSENT",
            "contact_history": [],
        },
        "ACC-EMPTY": {
            "account_id": "ACC-EMPTY",
            "consent_flags": {},
            "contact_history": [],
        },
    }
    monkeypatch.setattr(mcp_srv, "_load_accounts", lambda: fake_accounts)

    for acc_id in ("ACC-NOCONSENT", "ACC-EMPTY"):
        elig = mcp_srv.check_contact_eligibility(acc_id)
        assert elig["phone_eligible"] is False
        assert elig["outbound_reminder_eligible"] is False
        assert "CR-002:missing_consent_flags" in elig["blocking_reasons"]
