# DeepEval (Gemini Judge) & Pytest Agent Tests

> Reference for `deepeval` and `pytest`.

## 1. Custom Gemini Judge (`DeepEvalBaseLLM`)
Subclass `DeepEvalBaseLLM` so it works cleanly with our unified `get_llm()` (supporting both `service_account_key.json` / Vertex AI and `GOOGLE_API_KEY`) and includes rate-limit backoff:

```python
from deepeval.models import DeepEvalBaseLLM
from tenacity import retry, wait_exponential, stop_after_attempt

class GeminiDeepEvalJudge(DeepEvalBaseLLM):
    def __init__(self, llm):
        self.llm = llm

    def load_model(self):
        return self.llm

    @retry(wait=wait_exponential(min=2, max=30), stop=stop_after_attempt(5))
    def generate(self, prompt: str) -> str:
        return self.llm.invoke(prompt).content

    @retry(wait=wait_exponential(min=2, max=30), stop=stop_after_attempt(5))
    async def a_generate(self, prompt: str) -> str:
        resp = await self.llm.ainvoke(prompt)
        return resp.content

    def get_model_name(self) -> str:
        return getattr(self.llm, "model", "gemini-3.5-flash-lite")
```

## 2. Metrics (`scripts/run_eval.py`)
- `HallucinationMetric(threshold=0.5, model=judge)` (note: lower score = less hallucination; verify `score` polarity in installed DeepEval!)
- `FaithfulnessMetric(threshold=0.7, model=judge)`
- `AnswerRelevancyMetric(threshold=0.7, model=judge)`
- Deterministic treatment accuracy: `actual_treatment == expected_treatment` and `expected_rule_ids ⊆ cited_rule_ids`.

## 3. Required Pytest Files (`tests/`)
1. `tests/test_routing.py` — crafts states per supervisor routing table, asserts exact next node (fast, deterministic).
2. `tests/test_loops.py` — forces a loop state, asserts `step_count` / `recursion_limit` halts and escalates cleanly.
3. `tests/test_tool_contracts.py` — validates input/output schemas + >=1 error path for RAG tool and every MCP tool.
4. `tests/test_memory_persistence.py` — Session 1 writes durable fact -> graph/process teardown -> Session 2 (new `thread_id`, same `account_id`) recalls fact -> writes `logs/memory_test.log`.
