"""Verify that every file path, span_id, trace_id, and run_id cited in docs/ resolves."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"


def _load_known_ids() -> tuple[set[str], set[str], set[str]]:
    span_ids: set[str] = set()
    trace_ids: set[str] = set()
    run_ids: set[str] = set()

    for parquet_path in (ROOT_DIR / "traces").glob("*.parquet"):
        df = pd.read_parquet(parquet_path)
        span_ids.update(str(x) for x in df.index)
        if "context.span_id" in df.columns:
            span_ids.update(str(x) for x in df["context.span_id"].dropna())
        if "context.trace_id" in df.columns:
            trace_ids.update(str(x) for x in df["context.trace_id"].dropna())

    eval_path = ROOT_DIR / "reports" / "eval_report.json"
    if eval_path.exists():
        eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
        for c in eval_data.get("cases", []):
            if c.get("run_id"):
                run_ids.add(str(c["run_id"]))

    audit_path = ROOT_DIR / "logs" / "agent_actions.jsonl"
    if audit_path.exists():
        for line in audit_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("run_id"):
                    run_ids.add(str(rec["run_id"]))

    return span_ids, trace_ids, run_ids


def check_all_citations() -> int:
    span_ids, trace_ids, run_ids = _load_known_ids()
    errors: list[str] = []
    checked_paths = 0
    checked_ids = 0

    path_prefixes = ("src/", "mcp_server/", "scripts/", "tests/", "logs/", "traces/", "reports/", "docs/", "data/")

    for doc_path in sorted(DOCS_DIR.glob("*.md")):
        text = doc_path.read_text(encoding="utf-8")

        # Check cited repo paths in backticks
        for token in re.findall(r"`([^`]+)`", text):
            if any(token.startswith(p) for p in path_prefixes) and "*" not in token:
                target = ROOT_DIR / token.rstrip("/")
                checked_paths += 1
                if not target.exists():
                    errors.append(f"{doc_path.name}: missing cited path '{token}'")

        # Check span_id / trace_id / run_id citations in failure-analysis.md
        if doc_path.name == "failure-analysis.md":
            for sid in re.findall(r"span_id[^`\n]*`([0-9a-f]{16})`", text):
                checked_ids += 1
                if sid not in span_ids:
                    errors.append(f"{doc_path.name}: unresolved span_id '{sid}'")
            for tid in re.findall(r"trace_id[^`\n]*`([0-9a-f]{32})`", text):
                checked_ids += 1
                if tid not in trace_ids:
                    errors.append(f"{doc_path.name}: unresolved trace_id '{tid}'")
            for rid in re.findall(r"run_id:\s*\"([0-9a-f\-]{36})\"", text):
                checked_ids += 1
                if rid not in run_ids:
                    errors.append(f"{doc_path.name}: unresolved run_id '{rid}'")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"Citation check PASSED: {checked_paths} file paths and {checked_ids} trace/span/run IDs resolved."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(check_all_citations())
