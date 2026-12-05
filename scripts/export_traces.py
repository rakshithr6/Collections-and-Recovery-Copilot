"""Export Arize Phoenix trace spans to traces/phoenix_spans.parquet with amounts/PII masked."""

from __future__ import annotations

import sys
from pathlib import Path

from phoenix.client import Client

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import settings
from src.guardrails.pii import mask_amounts_text, mask_pii

TRACES_PATH = ROOT_DIR / "traces" / "phoenix_spans.parquet"

_TEXT_COLS_TO_MASK = [
    "attributes.input.value",
    "attributes.output.value",
    "attributes.llm.input_messages",
    "attributes.llm.output_messages",
    "attributes.metadata",
]


def _mask_cell(val):
    if val is None:
        return val
    if isinstance(val, str):
        return mask_amounts_text(mask_pii(val))
    return mask_amounts_text(mask_pii(str(val)))


def export_traces(project_name: str | None = None, out_path: Path | None = None) -> Path:
    """Fetch spans from local Phoenix, mask PII/amounts in payload columns, and save to Parquet."""
    proj = project_name or settings.phoenix_project_name
    dest = out_path or TRACES_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    client = Client()
    df = client.spans.get_spans_dataframe(project_name=proj)
    if df is None or df.empty:
        raise RuntimeError(f"No spans found in Phoenix project '{proj}'. Run a trace first.")

    for col in _TEXT_COLS_TO_MASK:
        if col in df.columns:
            df[col] = df[col].apply(_mask_cell)

    # Normalize mixed-type object columns (e.g. 'events') so pyarrow.to_parquet never fails
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].apply(lambda v: None if v is None else (v if isinstance(v, str) else str(v)))

    df.to_parquet(dest)
    print(f"Exported {len(df)} spans (masked) -> {dest}")
    return dest


if __name__ == "__main__":
    export_traces()
