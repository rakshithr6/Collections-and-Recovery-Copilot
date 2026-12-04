"""Export Arize Phoenix trace spans to traces/phoenix_spans.parquet."""

from __future__ import annotations

import sys
from pathlib import Path

from phoenix.client import Client

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import settings

TRACES_PATH = ROOT_DIR / "traces" / "phoenix_spans.parquet"


def export_traces(project_name: str | None = None, out_path: Path | None = None) -> Path:
    """Fetch spans from local Phoenix and save to Parquet."""
    proj = project_name or settings.phoenix_project_name
    dest = out_path or TRACES_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    client = Client()
    df = client.spans.get_spans_dataframe(project_name=proj)
    if df is None or df.empty:
        raise RuntimeError(f"No spans found in Phoenix project '{proj}'. Run a trace first.")
    df.to_parquet(dest)
    print(f"Exported {len(df)} spans -> {dest}")
    return dest


if __name__ == "__main__":
    export_traces()
