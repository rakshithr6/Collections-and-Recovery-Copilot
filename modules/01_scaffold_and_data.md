# Module 01 — Scaffold, Auth & Synthetic Data

## Goal
Set up a clean, secret-safe Git repository, Python virtual environment with pinned dependencies, unified Gemini configuration, and deterministic synthetic data.

## Files to Create
- `.gitignore` (must ignore `.env`, `service_account_key.json`, `*.db`, `data/chroma_db/`, `__pycache__/`, `.venv/`)
- `.env.example` (placeholders for `GOOGLE_API_KEY`, `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_GENAI_USE_VERTEXAI`, `GOOGLE_CLOUD_PROJECT`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `SETTLEMENT_APPROVAL_THRESHOLD=5000`, `PHOENIX_PROJECT_NAME`)
- `requirements.txt` (pinned after clean install)
- `src/config.py` (loads `.env`, defines thresholds, Gemini price table for `gemini-3.5-flash-lite` & `gemini-3.8-flash`, and `get_llm()` supporting both `service_account_key.json` and `GOOGLE_API_KEY`)
- `scripts/generate_synthetic_data.py` (seeded; parameterized `--num-accounts` for future paper scaling)
- `data/accounts/synthetic_accounts.json` (~20 accounts covering all 10 required scenarios)
- `data/policy_corpus/*.md` (8–12 markdown policy docs with `rule_id`, `title`, `version` front-matter)

## Tests & Verification
1. `git status` confirms `service_account_key.json` and `.env` are **untracked/ignored**.
2. Smoke test `get_llm().invoke("ping")` succeeds using `gemini-3.5-flash-lite`.
3. `python scripts/generate_synthetic_data.py` runs deterministically and contains zero unmasked PII/real numbers.
