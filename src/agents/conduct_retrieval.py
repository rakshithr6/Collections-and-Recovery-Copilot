"""Agentic RAG conduct-rules retrieval node (retrieval-in-the-loop via LangChain @tool)."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from src.config import get_llm
from src.resilience import safe_ainvoke
from src.state import CopilotState
from src.tools.logging_middleware import run_logged_async
from src.tools.rag_tool import search_conduct_policy


class QueryRewrite(BaseModel):
    query: str
    reason: str


async def conduct_retrieval_node(state: CopilotState) -> dict:
    """Retrieve relevant conduct rules via LangChain @tool so Phoenix logs TOOL spans."""
    account_view = state.get("account_view", {})
    segment = state.get("segment", {})
    elig = state.get("contact_eligibility", {})

    initial_query = (
        f"risk {segment.get('risk_tier', '')} hardship {segment.get('hardship_status', '')} "
        f"vulnerable {segment.get('vulnerable', False)} dpd {account_view.get('days_past_due', 0)} "
        f"balance {account_view.get('balance_due', 0)} contact frequency quiet hours do not call"
    )
    hits = await run_logged_async(
        "conduct_retrieval_agent",
        "search_conduct_policy",
        search_conduct_policy.ainvoke,
        input={"query": initial_query, "k": 5},
    )

    top_score = max((h["score"] for h in hits), default=0.0)
    if top_score < 0.35:
        llm = get_llm().with_structured_output(QueryRewrite)
        rewrite, err = await safe_ainvoke(
            llm,
            [
                SystemMessage(content="Rewrite the policy search query to retrieve relevant banking conduct rules."),
                HumanMessage(
                    content=(
                        f"Account: {json.dumps(account_view)}\n"
                        f"Segment: {json.dumps(segment)}\n"
                        f"Eligibility: {json.dumps(elig)}"
                    )
                ),
            ],
            actor="conduct_retrieval_agent",
            account_id=state.get("account_id", ""),
            run_id=state.get("run_id", ""),
        )
        if not err and rewrite is not None:
            second_hits = await run_logged_async(
                "conduct_retrieval_agent",
                "search_conduct_policy",
                search_conduct_policy.ainvoke,
                input={"query": rewrite.query, "k": 5},
            )
            seen = {h["rule_id"]: h for h in hits}
            for h in second_hits:
                if h["rule_id"] not in seen or h["score"] > seen[h["rule_id"]]["score"]:
                    seen[h["rule_id"]] = h
            hits = sorted(seen.values(), key=lambda x: x["score"], reverse=True)[:5]

    return {"retrieved_rules": hits}
