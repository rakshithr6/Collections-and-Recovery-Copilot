"""Arize Phoenix + OpenInference LangChain instrumentation."""

from __future__ import annotations

import logging
import socket
from typing import Any

from openinference.instrumentation.langchain import LangChainInstrumentor
from phoenix.otel import register

from src.config import settings

_TRACING_INITIALIZED = False
_PHOENIX_SESSION: Any = None


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def init_tracing(
    project_name: str | None = None,
    launch_ui: bool = True,
) -> Any:
    """Ensure local Arize Phoenix is listening on PHOENIX_PORT and instrument LangChain."""
    global _TRACING_INITIALIZED, _PHOENIX_SESSION
    if _TRACING_INITIALIZED:
        return _PHOENIX_SESSION

    proj = project_name or settings.phoenix_project_name
    port = settings.phoenix_port
    if launch_ui or not _is_port_open("127.0.0.1", port):
        try:
            import phoenix as px

            if not _is_port_open("127.0.0.1", port):
                _PHOENIX_SESSION = px.launch_app()
        except Exception as exc:
            logging.warning("Phoenix launch_app skipped/already running: %s", exc)

    if _is_port_open("127.0.0.1", port):
        tracer_provider = register(
            project_name=proj,
            endpoint=f"http://127.0.0.1:{port}/v1/traces",
            protocol="http/protobuf",
        )
        LangChainInstrumentor().instrument(tracer_provider=tracer_provider)

    _TRACING_INITIALIZED = True
    return _PHOENIX_SESSION


def shutdown_tracing() -> None:
    """Close in-process Phoenix server cleanly if we launched it."""
    global _PHOENIX_SESSION
    if _PHOENIX_SESSION is not None:
        try:
            import phoenix as px

            px.close_app()
        except Exception:
            pass
        _PHOENIX_SESSION = None
