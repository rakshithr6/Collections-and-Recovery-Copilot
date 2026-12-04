"""Arize Phoenix + OpenInference LangChain instrumentation."""

from __future__ import annotations

import logging
from typing import Any

from openinference.instrumentation.langchain import LangChainInstrumentor
from phoenix.otel import register

from src.config import settings

_TRACING_INITIALIZED = False
_PHOENIX_SESSION: Any = None


def init_tracing(
    project_name: str | None = None,
    launch_ui: bool = True,
) -> Any:
    """Launch local Arize Phoenix (localhost:6006) and instrument LangChain/LangGraph."""
    global _TRACING_INITIALIZED, _PHOENIX_SESSION
    if _TRACING_INITIALIZED:
        return _PHOENIX_SESSION

    proj = project_name or settings.phoenix_project_name
    if launch_ui:
        try:
            import phoenix as px

            _PHOENIX_SESSION = px.launch_app()
        except Exception as exc:
            logging.warning("Phoenix launch_app skipped/already running: %s", exc)

    tracer_provider = register(
        project_name=proj,
        endpoint=f"http://127.0.0.1:{settings.phoenix_port}/v1/traces",
        protocol="http/protobuf",
    )
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
    _TRACING_INITIALIZED = True
    return _PHOENIX_SESSION
