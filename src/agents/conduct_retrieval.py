"""Agentic RAG conduct-rules retrieval node (retrieval-in-the-loop)."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from src.config import get_llm
from src.state import CopilotState
from src.tools.logging_middleware import run_logged_sync
from src.tools.rag_tool import search_conduct_policy_raw


class QueryRewrite(BaseModel):
    query: str
    reason: str


async def conduct_retrieval_node(state: CopilotState) -> dict:
    """Retrieve relevant conduct rules via iterative query + relevance check (max 2 attempts)."""
    account_view = state.get("account_view", {})
    segment = state.get("segment", {})
    elig = state.get("contact_eligibility", {})

    initial_query = (
        f"risk {segment.get('risk_tier', '')} hardship {segment.get('hardship_status', '')} "
        f"vulnerable {segment.get('vulnerable', False)} dpd {account_view.get('days_past_due', 0)} "
        f"balance {account_view.get('balance_due', 0)} contact frequency quiet hours do not call"
    )
    hits = run_logged_sync(
        "conduct_retrieval_agent",
        "search_conduct_policy",
        search_conduct_policy_raw,
        query=initial_query,
        k=5,
    )

    # Retrieval-in-the-loop: if top score is weak, rewrite query with Gemini and re-query once
    top_score = max((h["score"] for h in hits), default=0.0)
    if top_score < 0.35:
        llm = get_llm().with_structured_output(QueryRewrite)
        rewrite: QueryRewrite = await llm.ainvoke(
            [
                SystemMessage(content="Rewrite the policy search query to retrieve relevant banking conduct rules."),
                HumanMessage(content=f"Account: {json.dumps(account_view)}\nSegment: {json.dumps(segment)}\nEligibility: {json.dumps(elig)}"),
            ]
        )
        second_hits = run_logged_sync(
            "conduct_retrieval_agent",
            "search_conduct_policy",
            search_conduct_policy_raw,
            query=rewrite.query,
            k=5,
        )
        seen = {h["rule_id"]: h for h in hits}
        for h in second_hits:
            if h["rule_id"] not in seen or h["score"] > seen[h["rule_id"]]["score"]:
                seen[h["rule_id"]] = h
        hits = sorted(seen.values(), key=lambda x: x["score"], reverse=True)[:5]

    return {"retrieved_rules": hits}
