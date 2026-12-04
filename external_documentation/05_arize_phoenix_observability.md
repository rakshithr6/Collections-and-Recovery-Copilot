# Arize Phoenix + OpenInference Observability

> Reference for `arize-phoenix` and `openinference-instrumentation-langchain`.

## 1. In-Process Setup (`src/observability/tracing.py`)
Must be **called** in the run path (`src/cli.py` / runner), not merely imported.

```python
import phoenix as px
from phoenix.otel import register
from openinference.instrumentation.langchain import LangChainInstrumentor

_TRACING_INITIALIZED = False

def init_tracing(project_name: str = "collections-copilot", launch_ui: bool = True):
    global _TRACING_INITIALIZED
    if _TRACING_INITIALIZED:
        return None
    session = px.launch_app() if launch_ui else None
    tracer_provider = register(project_name=project_name)
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
    _TRACING_INITIALIZED = True
    return session
```

- Phoenix UI runs at `http://localhost:6006`.
- Note: `px.launch_app()` stores data in `~/.phoenix` (or `PHOENIX_WORKING_DIR` env var) so `scripts/export_traces.py` can query spans from the same project/storage, or `export_traces.py` runs inside the same process right after executing the scenarios. **Running `export_traces.py` in-process right after the trace run is the most reliable way** to guarantee spans are present.

## 2. Exporting Spans (`scripts/export_traces.py` & `scripts/dashboard_data.py`)
```python
from phoenix.client import Client

client = Client()
spans_df = client.spans.get_spans_dataframe(project_name="collections-copilot")
spans_df.to_parquet("traces/phoenix_spans.parquet")
spans_df.to_csv("reports/dashboard_data.csv", index=False)
```
*(Verify `px.Client().get_spans_dataframe()` vs `phoenix.client.Client().spans.get_spans_dataframe()` against the installed `arize-phoenix` version.)*

## 3. Golden Signals (`scripts/golden_signals.py`)
Compute from `phoenix_spans.parquet`:
- **p50 / p95 latency** grouped by `span_kind`:
  - `LLM` -> thinking latency
  - `CHAIN` / `AGENT` -> acting latency
  - `TOOL` -> tool latency
- **Token totals:** sum `llm.token_count.prompt` and `llm.token_count.completion` from `LLM` spans.
- **Cost estimate:** `tokens * price_per_token` from `src/config.py`.
- **Accuracy & Hallucination rate:** imported directly from `reports/eval_report.json`.
