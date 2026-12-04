# Module 04 — Context Engineering & Tiered Memory

## Goal
Implement all 4 context engineering strategies + summarization + untrusted-text quarantine, and short/long-term tiered memory with verified cross-session recall.

## Files to Create
- `src/context/write.py` (persist intermediate rationale/notes outside prompt window)
- `src/context/select.py` (slice only relevant rules/history per worker)
- `src/context/compress.py` (condense long histories)
- `src/context/isolate.py` (per-worker state projection; separate message channels)
- `src/context/summarization.py` (summarize older turns above token threshold)
- `src/context/quarantine.py` (wrap `customer_message` in data-only channel + injection heuristic)
- `src/memory/short_term.py` (`AsyncSqliteSaver` helper)
- `src/memory/long_term.py` (persistent cross-session store keyed by `account_id`, masking any PII)
- `tests/test_memory_persistence.py` (Session 1 -> teardown -> Session 2 recall -> writes `logs/memory_test.log`)

## Tests & Verification
1. `pytest tests/test_memory_persistence.py` passes and produces `logs/memory_test.log`.
2. `python -m src.cli chat` demonstrates in-session context and cross-session memory recall.
