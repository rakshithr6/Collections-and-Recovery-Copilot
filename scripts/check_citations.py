"""Verify that every file path, span_id, trace_id, and run_id cited in docs/ resolves."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"

_SPAN_RE = re.compile(r"^[0-9a-f]{16}$")
_TRACE_RE = re.compile(r"^[0-9a-f]{32}$")
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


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

    for report_path in (ROOT_DIR / "reports").glob("eval_report*.json"):
        eval_data = json.loads(report_path.read_text(encoding="utf-8"))
        for c in eval_data.get("cases", []):
            if c.get("run_id"):
                run_ids.add(str(c["run_id"]))

    for log_name in ("agent_actions.jsonl", "tool_calls.jsonl"):
        log_path = ROOT_DIR / "logs" / log_name
        if log_path.exists():
            for line in log_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("run_id"):
                        run_ids.add(str(rec["run_id"]))

    return span_ids, trace_ids, run_ids


def check_all_citations(docs_dir: Path | None = None) -> int:
    target_docs = docs_dir or DOCS_DIR
    span_ids, trace_ids, run_ids = _load_known_ids()
    errors: list[str] = []
    checked_paths = 0
    checked_ids = 0

    path_prefixes = ("src/", "mcp_server/", "scripts/", "tests/", "logs/", "traces/", "reports/", "docs/", "data/")

    for doc_path in sorted(target_docs.glob("*.md")):
        text = doc_path.read_text(encoding="utf-8")

        for token in re.findall(r"`([^`]+)`", text):
            if any(token.startswith(p) for p in path_prefixes) and "*" not in token:
                file_part = token.split("::", 1)[0].rstrip("/")
                target = ROOT_DIR / file_part
                checked_paths += 1
                if not target.exists():
                    errors.append(f"{doc_path.name}: missing cited path '{token}'")

        if doc_path.name == "failure-analysis.md":
            # Split by "## Failure" sections to verify >= 3 failures each have >= 1 resolvable ID
            sections = re.split(r"^##\s+Failure\b", text, flags=re.MULTILINE)[1:]
            failures_with_ids = 0
            for idx, sec in enumerate(sections, start=1):
                sec_ids = 0
                for tok in re.findall(r"`([^`]+)`", sec):
                    tok_clean = tok.strip()
                    if _SPAN_RE.match(tok_clean):
                        checked_ids += 1
                        sec_ids += 1
                        if tok_clean not in span_ids:
                            errors.append(f"{doc_path.name} (Failure {idx}): unresolved span_id '{tok_clean}'")
                    elif _TRACE_RE.match(tok_clean):
                        checked_ids += 1
                        sec_ids += 1
                        if tok_clean not in trace_ids:
                            errors.append(f"{doc_path.name} (Failure {idx}): unresolved trace_id '{tok_clean}'")
                    elif _UUID_RE.match(tok_clean):
                        checked_ids += 1
                        sec_ids += 1
                        if tok_clean not in run_ids:
                            errors.append(f"{doc_path.name} (Failure {idx}): unresolved run_id '{tok_clean}'")
                if sec_ids >= 1:
                    failures_with_ids += 1

            if failures_with_ids < 3:
                errors.append(
                    f"{doc_path.name}: expected >= 3 failures each with >= 1 resolvable ID, found {failures_with_ids}"
                )

    if checked_ids == 0:
        errors.append("failure-analysis.md: zero trace/span/run IDs were checked")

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
