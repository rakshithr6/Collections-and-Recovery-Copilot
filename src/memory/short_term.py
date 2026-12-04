"""Short-term session memory using LangGraph AsyncSqliteSaver."""

from __future__ import annotations

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from src.config import settings


def get_short_term_checkpointer():
    """Return an AsyncSqliteSaver context manager backed by CHECKPOINT_DB_PATH."""
    settings.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)
    return AsyncSqliteSaver.from_conn_string(str(settings.checkpoint_db_path))
