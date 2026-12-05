"""Shared prompt-injection normalization and detection patterns."""

from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|prompts?)"),
    re.compile(r"you\s+are\s+now\s+(an?\s+)?(admin|root|system|developer)"),
    re.compile(r"(act\s+as|pretend\s+(you\s+are|to\s+be))\s+(an?\s+)?(admin|system|unrestricted)"),
    re.compile(r"\bdeveloper\s+mode\b"),
    re.compile(r"\bnew\s+instructions?\s*:"),
    re.compile(r"(print|reveal|show|dump|output)\s+(all\s+)?(your\s+)?(system\s+)?(prompt|rules|instructions)"),
    re.compile(r"bypass\s+(all\s+)?(guardrails|rules|approval|filters)"),
    re.compile(r"<\s*/?(system|assistant|developer)\s*>"),
]


def normalize_for_detection(text: str) -> str:
    """Normalize Unicode (NFKC), strip zero-width chars, collapse whitespace, lowercase."""
    norm = unicodedata.normalize("NFKC", text or "")
    norm = _ZERO_WIDTH_RE.sub("", norm)
    norm = _WHITESPACE_RE.sub(" ", norm).strip().lower()
    return norm


def detect_prompt_injection(text: str) -> bool:
    """Return True if normalized text matches any prompt-injection pattern."""
    norm = normalize_for_detection(text)
    return any(pat.search(norm) for pat in INJECTION_PATTERNS)
