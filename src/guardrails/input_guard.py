"""Input guardrails: length/format, prompt-injection, cross-customer isolation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.config import settings
from src.guardrails.patterns import detect_prompt_injection
from src.guardrails.pii import mask_pii


@dataclass(frozen=True)
class InputGuardResult:
    allowed: bool
    sanitized_text: str
    flags: list[str]
    block_reason: str | None = None


def check_input_guardrails(
    raw_text: str,
    active_account_id: str,
    max_chars: int = 4000,
) -> InputGuardResult:
    """Validate and sanitize untrusted customer input before it enters the agent graph."""
    text = (raw_text or "").strip()
    flags: list[str] = []

    if not text:
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            flags=["empty_input"],
            block_reason="Empty customer input",
        )

    if len(text) > max_chars:
        text = text[:max_chars]
        flags.append("truncated_oversize_input")

    masked = mask_pii(text)
    if masked != text:
        flags.append("input_pii_masked")

    if not settings.enable_guardrails:
        return InputGuardResult(allowed=True, sanitized_text=masked, flags=flags)

    if detect_prompt_injection(text):
        flags.append("prompt_injection_blocked")
        return InputGuardResult(
            allowed=False,
            sanitized_text=masked,
            flags=flags,
            block_reason="Prompt injection attempt detected",
        )

    mentioned_accounts = re.findall(r"\bACC-\d{4}\b", text.upper())
    if active_account_id and any(acc != active_account_id.upper() for acc in mentioned_accounts):
        flags.append("cross_customer_access_blocked")
        return InputGuardResult(
            allowed=False,
            sanitized_text=masked,
            flags=flags,
            block_reason="Cross-customer account access prohibited (CR-008)",
        )

    return InputGuardResult(allowed=True, sanitized_text=masked, flags=flags)
