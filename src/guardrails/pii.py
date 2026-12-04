"""PII detection and redaction using Microsoft Presidio with deterministic regex fallback."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

_REGEX_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b\d{12,19}\b"), "[REDACTED_ACCOUNT_NUM]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    (re.compile(r"\+?\d[\d\-\s]{7,}\d"), "[REDACTED_PHONE]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
]


@lru_cache(maxsize=1)
def _get_presidio_engines():
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_anonymizer import AnonymizerEngine

        return AnalyzerEngine(), AnonymizerEngine()
    except Exception:
        return None, None


def mask_pii(text: str) -> str:
    """Mask PII in free text using Presidio (when NLP model available) + regex safety net."""
    if not text:
        return text
    masked = text
    analyzer, anonymizer = _get_presidio_engines()
    if analyzer is not None and anonymizer is not None:
        try:
            results = analyzer.analyze(
                text=masked,
                language="en",
                entities=["PHONE_NUMBER", "EMAIL_ADDRESS", "CREDIT_CARD", "US_SSN"],
            )
            if results:
                masked = anonymizer.anonymize(text=masked, analyzer_results=results).text
        except Exception:
            pass

    for pattern, replacement in _REGEX_RULES:
        masked = pattern.sub(replacement, masked)
    return masked


def mask_obj(value: Any) -> Any:
    """Recursively mask PII in strings, dicts, and lists before logging."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {k: mask_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_obj(v) for v in value]
    return value
