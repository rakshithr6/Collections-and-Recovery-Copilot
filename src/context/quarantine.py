"""QUARANTINE strategy (NFR-03): isolate untrusted customer text as data-only."""

from __future__ import annotations

from src.config import settings
from src.guardrails.patterns import detect_prompt_injection


def is_injection_suspect(text: str) -> bool:
    """Delegate prompt-injection detection to shared normalized patterns."""
    return detect_prompt_injection(text)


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
