"""Export Phoenix spans to reports/dashboard_data.csv alongside dashboard.png."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

TRACES_PATH = ROOT_DIR / "traces" / "phoenix_spans.parquet"
DASHBOARD_CSV_PATH = ROOT_DIR / "reports" / "dashboard_data.csv"


def export_dashboard_csv(traces_path: Path | None = None, out_path: Path | None = None) -> Path:
    """Write underlying Phoenix span metrics to CSV for the cost/latency dashboard."""
    src = traces_path or TRACES_PATH
    dest = out_path or DASHBOARD_CSV_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(src)
    df.to_csv(dest, index=True)
    print(f"Exported {len(df)} rows -> {dest}")
    return dest


if __name__ == "__main__":
    export_dashboard_csv()
