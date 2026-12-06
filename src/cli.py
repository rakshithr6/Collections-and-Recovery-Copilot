"""CLI entrypoint for Collections & Recovery Copilot."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
import warnings
from typing import Optional

os.environ.setdefault("GRPC_VERBOSITY", "ERROR")
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("FASTMCP_LOG_LEVEL", "WARNING")

warnings.simplefilter("ignore")
for _noisy_logger in ("phoenix", "openinference", "mcp", "httpx", "chromadb", "sentence_transformers"):
    logging.getLogger(_noisy_logger).setLevel(logging.ERROR)

import typer
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from src.config import settings
from src.graph import build_graph
from src.memory.long_term import PersistentLongTermMemory
from src.memory.short_term import get_short_term_checkpointer
from src.observability.tracing import init_tracing, shutdown_tracing

app = typer.Typer(help="Collections & Recovery Copilot CLI")


def _load_account_message(account_id: str) -> str:
    accounts = json.loads(settings.accounts_path.read_text(encoding="utf-8"))
    for acc in accounts:
        if acc["account_id"] == account_id:
            return acc.get("customer_message", "")
    raise typer.BadParameter(f"Unknown account_id: {account_id}")


async def _run_account(account_id: str, session_id: str, message: str | None) -> dict:
    init_tracing(launch_ui=False)
    msg = message if message is not None else _load_account_message(account_id)
    run_id = str(uuid.uuid4())
    settings.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)

    async with get_short_term_checkpointer() as checkpointer:
        await checkpointer.setup()
        ltm = PersistentLongTermMemory()
        graph = build_graph(checkpointer=checkpointer, store=ltm.store)
        config = {
            "configurable": {"thread_id": session_id},
            "recursion_limit": settings.max_graph_steps * 2 + 5,
            "metadata": {"run_id": run_id, "session_id": session_id, "account_id": account_id},
        }
        initial_state = {
            "messages": [HumanMessage(content=msg)],
            "account_id": account_id,
            "quarantined_text": msg,
            "step_count": 0,
            "errors": [],
            "guardrail_flags": [],
            "session_id": session_id,
            "run_id": run_id,
        }
        result = await graph.ainvoke(initial_state, config=config)

        snap = await graph.aget_state(config)
        if snap.tasks and snap.tasks[0].interrupts:
            payload = snap.tasks[0].interrupts[0].value
            typer.echo("\n[HUMAN APPROVAL REQUIRED]")
            typer.echo(json.dumps(payload, indent=2, default=str))
            decision = typer.prompt("Enter decision (approve/reject)", default="approve")
            result = await graph.ainvoke(Command(resume=decision), config=config)

        return result


@app.command()
def run(
    account: str = typer.Option(..., "--account", help="Synthetic account ID, e.g. ACC-0001"),
    session: Optional[str] = typer.Option(None, "--session", help="Session / thread ID (defaults to per-account)"),
    message: Optional[str] = typer.Option(None, "--message", help="Override customer message"),
) -> None:
    """Run a single account through the Collections & Recovery Copilot graph."""
    session_id = session or f"session-{account}"
    try:
        result = asyncio.run(_run_account(account, session_id, message))
        typer.echo("\n=== Copilot Output ===")
        typer.echo(result.get("final_response", ""))
    finally:
        shutdown_tracing()


@app.command()
def chat(
    account: str = typer.Option("ACC-0001", "--account", help="Synthetic account ID"),
    session: str = typer.Option("chat-session", "--session", help="Session / thread ID"),
) -> None:
    """Interactive multi-turn session for context retention."""
    typer.echo(f"Starting chat for {account} (session={session}). Type 'exit' to quit.")
    while True:
        user_msg = typer.prompt("Customer/Operator")
        if user_msg.strip().lower() in {"exit", "quit"}:
            break
        result = asyncio.run(_run_account(account, session, user_msg))
        typer.echo(f"\nCopilot: {result.get('final_response', '')}\n")


@app.command()
def regenerate() -> None:
    """Regenerate Phoenix traces, DeepEval report, and golden signals."""
    from scripts.regenerate_evidence import regenerate_all

    regenerate_all()


if __name__ == "__main__":
    # Skip interpreter finalization: gRPC/Chroma threads can segfault at shutdown on some
    # Python builds (e.g. 3.14). All work is complete and flushed before this point.
    import os
    import sys

    _code = 0
    try:
        app()
    except SystemExit as exc:
        _code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except BaseException:
        import traceback

        traceback.print_exc()
        _code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_code)
