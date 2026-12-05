"""Single-command evidence regenerator: pure copilot Phoenix traces, DeepEval, golden signals, CSV."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.observability.tracing import init_tracing
from scripts.capture_dashboard import capture_phoenix_dashboard
from scripts.dashboard_data import export_dashboard_csv
from scripts.export_traces import export_traces
from scripts.golden_signals import compute_golden_signals
from scripts.run_eval import collect_golden_outputs, score_collected_outputs


def regenerate_all(launch_ui: bool = True) -> None:
    """Launch Phoenix, run copilot golden set, export pure copilot traces/dashboard, then run DeepEval."""
    print("1/5 Launching Arize Phoenix and instrumenting LangChain...")
    init_tracing(launch_ui=launch_ui)

    print("2/5 Running copilot across all 20 golden cases...")
    collected = collect_golden_outputs()

    # Flush spans and export BEFORE DeepEval runs so traces & cost reflect pure copilot calls
    time.sleep(3)

    print("3/5 Exporting pure copilot Phoenix spans to Parquet & structural CSV...")
    traces_path = export_traces()
    export_dashboard_csv(traces_path=traces_path)

    if launch_ui:
        print("4/5 Capturing Phoenix UI dashboard screenshot -> reports/dashboard.png...")
        capture_phoenix_dashboard()

    print("5/5 Scoring copilot outputs with DeepEval and computing golden signals...")
    score_collected_outputs(collected)
    compute_golden_signals(traces_path=traces_path)
    print("Evidence regeneration complete!")


if __name__ == "__main__":
    import os
    import sys

    _code = 0
    try:
        regenerate_all(launch_ui=True)
    except SystemExit as exc:
        _code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except BaseException:
        import traceback

        traceback.print_exc()
        _code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_code)
