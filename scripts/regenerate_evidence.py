"""Single-command evidence regenerator: Phoenix traces, DeepEval, golden signals, CSV."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.observability.tracing import init_tracing
from scripts.dashboard_data import export_dashboard_csv
from scripts.export_traces import export_traces
from scripts.golden_signals import compute_golden_signals
from scripts.run_eval import run_evaluation_sync


def regenerate_all(launch_ui: bool = True) -> None:
    """Launch Phoenix, run full golden-set eval + traces, export Parquet/CSV, compute signals."""
    print("1/4 Launching Arize Phoenix and instrumenting LangChain...")
    init_tracing(launch_ui=launch_ui)

    print("2/4 Running DeepEval evaluation over golden_set.json...")
    run_evaluation_sync()

    # Allow OTel batch span processor to flush spans to Phoenix
    time.sleep(3)

    print("3/4 Exporting Phoenix spans to Parquet & dashboard CSV...")
    traces_path = export_traces()
    export_dashboard_csv(traces_path=traces_path)

    print("4/4 Computing golden signals report...")
    compute_golden_signals(traces_path=traces_path)
    print("Evidence regeneration complete!")


if __name__ == "__main__":
    regenerate_all(launch_ui=True)
