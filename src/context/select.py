"""SELECT strategy: pull only relevant policy rules and history slices into worker prompts."""

from __future__ import annotations

from typing import Any


def select_relevant_rules(
    rules: list[dict[str, Any]],
    max_rules: int = 3,
    min_score: float = 0.25,
) -> list[dict[str, Any]]:
    """Return top-k conduct rules above min_score for focused worker context."""
    filtered = [r for r in rules if float(r.get("score", 0.0)) >= min_score]
    ranked = sorted(filtered or rules, key=lambda r: float(r.get("score", 0.0)), reverse=True)
    return ranked[:max_rules]


def select_recent_history(history: list[str], limit: int = 6) -> list[str]:
    """Select the most recent payment history entries."""
    return history[-limit:] if len(history) > limit else list(history)
