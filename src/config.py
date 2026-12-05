"""Centralized configuration, thresholds, pricing table, and LLM factory."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from google.oauth2 import service_account
from langchain_google_genai import ChatGoogleGenerativeAI

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

# Gemini pricing per 1M tokens (USD) — Vertex AI Standard/Global rates (Dec 2026)
# Used by scripts/golden_signals.py to estimate run cost from Phoenix token spans.
GEMINI_PRICING_PER_1M: dict[str, dict[str, float]] = {
    "gemini-3.5-flash-lite": {"input": 0.30, "output": 2.50},
    "gemini-3.8-flash": {"input": 0.75, "output": 3.75},
    "gemini-4-hydrogen": {"input": 1.50, "output": 7.50},
}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    # Auth
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    google_application_credentials: str = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    google_genai_use_vertexai: bool = _env_bool("GOOGLE_GENAI_USE_VERTEXAI", False)
    google_cloud_project: str = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    google_cloud_location: str = os.getenv("GOOGLE_CLOUD_LOCATION", "global")

    # Models
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_judge_model: str = os.getenv("GEMINI_JUDGE_MODEL", "gemini-3.5-flash-lite")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

    # Domain thresholds & loop/resilience guards
    settlement_approval_threshold: float = float(os.getenv("SETTLEMENT_APPROVAL_THRESHOLD", "5000.0"))
    max_contacts_per_7_days: int = int(os.getenv("MAX_CONTACTS_PER_7_DAYS", "3"))
    quiet_hours_start: int = int(os.getenv("QUIET_HOURS_START", "21"))
    quiet_hours_end: int = int(os.getenv("QUIET_HOURS_END", "8"))
    max_graph_steps: int = int(os.getenv("MAX_GRAPH_STEPS", "15"))
    llm_timeout_s: float = float(os.getenv("LLM_TIMEOUT_S", "30.0"))
    llm_max_retries: int = int(os.getenv("LLM_MAX_RETRIES", "2"))

    # Storage & observability paths
    accounts_path: Path = ROOT_DIR / "data" / "accounts" / "synthetic_accounts.json"
    policy_corpus_dir: Path = ROOT_DIR / "data" / "policy_corpus"
    golden_set_path: Path = ROOT_DIR / "data" / "golden_set" / "golden_set.json"
    checkpoint_db_path: Path = ROOT_DIR / os.getenv("CHECKPOINT_DB_PATH", "data/checkpoints.db")
    long_term_db_path: Path = ROOT_DIR / os.getenv("LONG_TERM_DB_PATH", "data/long_term_memory.db")
    chroma_persist_dir: Path = ROOT_DIR / os.getenv("CHROMA_PERSIST_DIR", "data/chroma_db")
    phoenix_project_name: str = os.getenv("PHOENIX_PROJECT_NAME", "collections-copilot")
    phoenix_port: int = int(os.getenv("PHOENIX_PORT", "6006"))

    # Feature / ablation flags (useful for evaluation & future paper experiments)
    enable_deterministic_veto: bool = _env_bool("ENABLE_DETERMINISTIC_VETO", True)
    enable_guardrails: bool = _env_bool("ENABLE_GUARDRAILS", True)
    enable_quarantine: bool = _env_bool("ENABLE_QUARANTINE", True)


settings = Settings()


def get_llm(model_name: str | None = None, temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    """Create a ChatGoogleGenerativeAI client using Vertex AI service account or API key."""
    model = model_name or settings.gemini_model
    creds_path = settings.google_application_credentials

    if settings.google_genai_use_vertexai and creds_path:
        resolved = Path(creds_path)
        if not resolved.is_absolute():
            resolved = ROOT_DIR / resolved
        if resolved.exists():
            creds = service_account.Credentials.from_service_account_file(
                str(resolved),
                scopes=["https://www.googleapis.com/auth/cloud-platform"],
            )
            return ChatGoogleGenerativeAI(
                model=model,
                temperature=temperature,
                credentials=creds,
                project=settings.google_cloud_project,
                location=settings.google_cloud_location,
                vertexai=True,
                timeout=settings.llm_timeout_s,
                max_retries=settings.llm_max_retries,
            )

    if settings.google_api_key:
        return ChatGoogleGenerativeAI(
            model=model,
            temperature=temperature,
            google_api_key=settings.google_api_key,
            timeout=settings.llm_timeout_s,
            max_retries=settings.llm_max_retries,
        )

    raise RuntimeError(
        "No Gemini credentials configured. Set GOOGLE_APPLICATION_CREDENTIALS + "
        "GOOGLE_GENAI_USE_VERTEXAI=true + GOOGLE_CLOUD_PROJECT, or set GOOGLE_API_KEY."
    )


def extract_text(response) -> str:
    """Safely extract plain text from a LangChain AIMessage (handles str or content blocks)."""
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(p for p in parts if p).strip()
    return str(content)


def estimate_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate USD cost for a Gemini call using GEMINI_PRICING_PER_1M."""
    rates = GEMINI_PRICING_PER_1M.get(model_name, GEMINI_PRICING_PER_1M["gemini-3.5-flash-lite"])
    return round(
        (input_tokens / 1_000_000) * rates["input"]
        + (output_tokens / 1_000_000) * rates["output"],
        6,
    )
