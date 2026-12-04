"""WRITE strategy: persist intermediate scratchpad notes outside the prompt window."""

from __future__ import annotations

from typing import Any


def write_scratchpad_note(
    scratchpad: dict[str, Any] | None,
    key: str,
    note: str,
) -> dict[str, Any]:
    """Store intermediate rationale or observations in state scratchpad rather than chat history."""
    updated = dict(scratchpad or {})
    updated[key] = note.strip()
    return updated
