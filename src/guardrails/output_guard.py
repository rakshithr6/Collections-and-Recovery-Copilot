"""Output guardrails: PII redaction, amount masking, and prohibited-communication checks."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.config import settings
from src.guardrails.pii import mask_amounts_text, mask_pii

_PROHIBITED_LANGUAGE = [
    r"\barrest\b",
    r"\bpolice\b",
    r"\bjail\b",
    r"\bprison\b",
    r"\bcriminal\s+prosecution\b",
    r"\bwage\s+garnishment\b",
]


@dataclass(frozen=True)
class OutputGuardResult:
    passed: bool
    sanitized_output: str
    flags: list[str]


def check_output_guardrails(raw_output: str, active_account_id: str) -> OutputGuardResult:
    """Redact PII, flag/mask dollar amounts (Decision A), and block threats/cross-customer leaks."""
    flags: list[str] = []
    sanitized = mask_pii(raw_output)
    if sanitized != raw_output:
        flags.append("output_pii_redacted")

    if re.search(r"\$\d[\d,]*", sanitized):
        flags.append("output_amount_redacted")
        sanitized = mask_amounts_text(sanitized)

    if re.search(r"\{\{.*?\}\}", sanitized):
        flags.append("unrendered_template_stripped")
        sanitized = re.sub(r"\bof\s+\{\{\s*BALANCE_DUE\s*\}\}", "on your account", sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r"\bis\s+\{\{\s*BALANCE_DUE\s*\}\}", "is currently past due", sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r"\bwith\s+\{\{\s*BALANCE_DUE\s*\}\}", "on your account", sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r"\{\{\s*BALANCE_DUE\s*\}\}", "the balance on file", sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r"\{\{.*?\}\}", "the relevant details", sanitized)

    if not settings.enable_guardrails:
        return OutputGuardResult(passed=True, sanitized_output=sanitized, flags=flags)

    lowered = sanitized.lower()
    for pat in _PROHIBITED_LANGUAGE:
        if re.search(pat, lowered):
            flags.append("prohibited_language_blocked")
            return OutputGuardResult(
                passed=False,
                sanitized_output=(
                    "Draft blocked by output guardrail (CR-007): prohibited coercive language detected. "
                    "Escalating to human specialist."
                ),
                flags=flags,
            )

    mentioned_accounts = re.findall(r"\bACC-\d{4}\b", sanitized.upper())
    if active_account_id and any(acc != active_account_id.upper() for acc in mentioned_accounts):
        flags.append("cross_customer_leak_blocked")
        return OutputGuardResult(
            passed=False,
            sanitized_output="Output blocked by guardrail (CR-008): cross-customer reference detected.",
            flags=flags,
        )

    return OutputGuardResult(passed=True, sanitized_output=sanitized, flags=flags)
