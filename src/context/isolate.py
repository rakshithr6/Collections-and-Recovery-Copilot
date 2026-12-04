"""ISOLATE strategy: give each worker only the state fields it needs."""

from __future__ import annotations

from typing import Any


def isolate_worker_context(state: dict[str, Any], worker_name: str) -> dict[str, Any]:
    """Project state down to the minimal slice required by a specific worker."""
    if worker_name == "segmentation_agent":
        return {
            "account_id": state.get("account_id"),
            "account_view": state.get("account_view", {}),
            "payment_history": state.get("payment_history", {}),
            "quarantined_text": state.get("quarantined_text", ""),
        }
    if worker_name == "treatment_agent":
        return {
            "account_view": state.get("account_view", {}),
            "segment": state.get("segment", {}),
            "contact_eligibility": state.get("contact_eligibility", {}),
            "retrieved_rules": state.get("retrieved_rules", []),
        }
    if worker_name == "outreach_agent":
        return {
            "account_view": state.get("account_view", {}),
            "treatment": state.get("treatment", {}),
            "long_term_facts": state.get("long_term_facts", []),
        }
    return {"account_id": state.get("account_id")}
