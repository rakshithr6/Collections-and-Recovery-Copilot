"""Compute Phoenix-derived golden signals + DeepEval metrics -> reports/golden_signals.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import estimate_cost_usd, settings

TRACES_PATH = ROOT_DIR / "traces" / "phoenix_spans.parquet"
EVAL_REPORT_PATH = ROOT_DIR / "reports" / "eval_report.json"
GOLDEN_SIGNALS_PATH = ROOT_DIR / "reports" / "golden_signals.json"


def _latency_stats(df: pd.DataFrame, kinds: list[str]) -> dict[str, Any]:
    if "span_kind" not in df.columns or df.empty:
        return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0}
    sub = df[df["span_kind"].isin(kinds)].copy()
    if sub.empty:
        return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0}
    if "latency_ms" in sub.columns:
        lat = pd.to_numeric(sub["latency_ms"], errors="coerce").dropna()
    elif "start_time" in sub.columns and "end_time" in sub.columns:
        start = pd.to_datetime(sub["start_time"])
        end = pd.to_datetime(sub["end_time"])
        lat = ((end - start).dt.total_seconds() * 1000.0).dropna()
    else:
        return {"count": int(len(sub)), "p50_ms": 0.0, "p95_ms": 0.0}

    if lat.empty:
        return {"count": int(len(sub)), "p50_ms": 0.0, "p95_ms": 0.0}
    return {
        "count": int(len(lat)),
        "p50_ms": round(float(lat.quantile(0.50)), 2),
        "p95_ms": round(float(lat.quantile(0.95)), 2),
    }


def _sum_col(df: pd.DataFrame, candidates: list[str]) -> int:
    for col in candidates:
        if col in df.columns:
            return int(pd.to_numeric(df[col], errors="coerce").fillna(0).sum())
    return 0


def compute_golden_signals(
    traces_path: Path | None = None,
    eval_path: Path | None = None,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Derive latency, token, cost, and accuracy/hallucination golden signals."""
    df = pd.read_parquet(traces_path or TRACES_PATH)
    eval_data = json.loads((eval_path or EVAL_REPORT_PATH).read_text(encoding="utf-8"))

    llm_df = df[df["span_kind"] == "LLM"] if "span_kind" in df.columns else df
    input_tokens = _sum_col(
        llm_df, ["attributes.llm.token_count.prompt", "llm.token_count.prompt"]
    )
    output_tokens = _sum_col(
        llm_df, ["attributes.llm.token_count.completion", "llm.token_count.completion"]
    )

    cost_usd = estimate_cost_usd(settings.gemini_model, input_tokens, output_tokens)

    summary = eval_data.get("summary", {})
    report = {
        "project": settings.phoenix_project_name,
        "model": settings.gemini_model,
        "total_spans": int(len(df)),
        "latency_ms": {
            "thinking_llm": _latency_stats(df, ["LLM"]),
            "acting_chain_agent": _latency_stats(df, ["CHAIN", "AGENT"]),
            "tool": _latency_stats(df, ["TOOL"]),
        },
        "tokens": {
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens,
        },
        "estimated_cost_usd": cost_usd,
        "evaluation": {
            "treatment_behavior_accuracy": summary.get("treatment_behavior_accuracy", 0.0),
            "hallucination_rate": summary.get("hallucination_rate", 0.0),
            "faithfulness_mean": summary.get("faithfulness_mean", 0.0),
            "answer_relevancy_mean": summary.get("answer_relevancy_mean", 0.0),
        },
    }

    dest = out_path or GOLDEN_SIGNALS_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote golden signals -> {dest}")
    return report


if __name__ == "__main__":
    compute_golden_signals()
