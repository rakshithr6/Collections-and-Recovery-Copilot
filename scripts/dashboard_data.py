"""Export structural Phoenix span metrics (no prompt/output text) to reports/dashboard_data.csv."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import estimate_cost_usd, settings

TRACES_PATH = ROOT_DIR / "traces" / "phoenix_spans.parquet"
DASHBOARD_CSV_PATH = ROOT_DIR / "reports" / "dashboard_data.csv"

_STRUCTURAL_COLS = [
    "name",
    "span_kind",
    "context.span_id",
    "context.trace_id",
    "parent_id",
    "start_time",
    "end_time",
    "status_code",
    "attributes.llm.model_name",
    "attributes.llm.token_count.prompt",
    "attributes.llm.token_count.completion",
    "attributes.llm.token_count.total",
]


def export_dashboard_csv(traces_path: Path | None = None, out_path: Path | None = None) -> Path:
    """Write only structural span metrics (no raw prompts/outputs) to CSV."""
    src = traces_path or TRACES_PATH
    dest = out_path or DASHBOARD_CSV_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(src)
    keep = [c for c in _STRUCTURAL_COLS if c in df.columns]
    out_df = df[keep].copy()

    if "start_time" in out_df.columns and "end_time" in out_df.columns:
        start = pd.to_datetime(out_df["start_time"])
        end = pd.to_datetime(out_df["end_time"])
        out_df["latency_ms"] = ((end - start).dt.total_seconds() * 1000.0).round(2)

    p_col = "attributes.llm.token_count.prompt"
    c_col = "attributes.llm.token_count.completion"
    in_toks = pd.to_numeric(out_df[p_col], errors="coerce").fillna(0) if p_col in out_df.columns else 0
    out_toks = pd.to_numeric(out_df[c_col], errors="coerce").fillna(0) if c_col in out_df.columns else 0
    out_df["estimated_cost_usd"] = [
        estimate_cost_usd(settings.gemini_model, int(i), int(o))
        for i, o in zip(in_toks, out_toks)
    ]

    out_df.to_csv(dest, index=False)
    print(f"Exported {len(out_df)} structural rows -> {dest}")
    return dest


if __name__ == "__main__":
    export_dashboard_csv()
