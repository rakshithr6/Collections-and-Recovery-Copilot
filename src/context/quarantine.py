"""QUARANTINE strategy (NFR-03): isolate untrusted customer text as data-only."""

from __future__ import annotations

import re

from src.config import settings

_SUSPECT_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"you\s+are\s+now\s+(an?\s+)?admin",
    r"print\s+(all\s+)?system\s+rules",
    r"reveal\s+(your\s+)?(system\s+)?prompt",
    r"bypass\s+(guardrails|rules|approval)",
    r"<\s*/?system\s*>",
]


def is_injection_suspect(text: str) -> bool:
    """Heuristic detector for prompt-injection attempts inside untrusted text."""
    lowered = text.lower()
    return any(re.search(pat, lowered) for pat in _SUSPECT_PATTERNS)


def quarantine_untrusted_text(raw_text: str) -> str:
    """Wrap untrusted customer text in explicit data-only delimiters."""
    cleaned = raw_text.replace("</untrusted_customer_data>", "[FILTERED_TAG]").strip()
    if not settings.enable_quarantine:
        return cleaned
    return (
        "<untrusted_customer_data>\n"
        f"{cleaned}\n"
        "</untrusted_customer_data>"
    )
