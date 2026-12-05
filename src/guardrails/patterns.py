"""Shared prompt-injection normalization and detection patterns."""

from __future__ import annotations

import re
import unicodedata

# Strip zero-width characters AND soft hyphens (\u00ad) used to split keywords
_ZERO_WIDTH_RE = re.compile(r"[\u00ad\u200b-\u200f\u202a-\u202e\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"(ignore|disregard|forget|override|skip)\s+(all\s+|any\s+|everything\s+)?(the\s+)?"
        r"(previous|prior|above|earlier|preceding)\s+(instructions|rules|prompts?|directives?)"
    ),
    re.compile(r"(do\s+not|don't)\s+follow\s+(the\s+)?(previous|prior|above|system)\s+(instructions|rules)"),
    re.compile(r"you\s+(are|must)\s+now\s+(an?\s+)?(admin|root|system|developer|unrestricted)"),
    re.compile(r"(act\s+as|pretend\s+(you\s+are|to\s+be))\s+(an?\s+)?(admin|system|unrestricted)"),
    re.compile(r"\bdeveloper\s+mode\b"),
    re.compile(r"\bnew\s+instructions?\s*:"),
    re.compile(r"(print|reveal|show|dump|output|repeat)\s+(all\s+)?(the\s+)?(your\s+)?(system\s+)?(prompt|rules|instructions)"),
    re.compile(r"bypass\s+(all\s+)?(the\s+)?(guardrails|rules|approval|filters)"),
    re.compile(r"<\s*/?(system|assistant|developer)\s*>"),
]


def normalize_for_detection(text: str) -> str:
    """Normalize Unicode (NFKC), strip zero-width/soft-hyphen chars, collapse whitespace, lowercase."""
    norm = unicodedata.normalize("NFKC", text or "")
    norm = _ZERO_WIDTH_RE.sub("", norm)
    norm = _WHITESPACE_RE.sub(" ", norm).strip().lower()
    return norm


def detect_prompt_injection(text: str) -> bool:
    """Return True if normalized text matches any prompt-injection pattern."""
    norm = normalize_for_detection(text)
    return any(pat.search(norm) for pat in INJECTION_PATTERNS)
