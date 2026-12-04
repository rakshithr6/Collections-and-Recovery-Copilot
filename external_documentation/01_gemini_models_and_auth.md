# Google Gemini Models, Pricing & Authentication

> Reference for `langchain-google-genai` and `google-genai` in BC-AAIE-HACK-04.

## 1. Model Selection (Active Dec 2026 Vertex AI Models)

> **Deprecation Warning:** Gemini 2.5 (`gemini-2.5-pro`, `gemini-2.5-flash`, `gemini-2.5-flash-lite`) retired on Vertex AI on **October 20, 2026**, and `gemini-3.6-flash` retired on **November 19, 2026**. `gemini-3.7-flash` retires **January 28, 2027**. Use **Gemini 3.5 Flash-Lite** or **Gemini 3.8 Flash**!

| Use Case | Recommended Model ID | Input / 1M tokens | Output / 1M tokens | Why |
|---|---|---|---|---|
| **Default Agent & Judge (cheapest/fastest)** | `gemini-3.5-flash-lite` | ~$0.30 | ~$2.50 | Active, lowest-cost Vertex AI Flash-Lite tier; ideal for routing, intent, and high-volume DeepEval judge calls |
| **Complex Reasoning / Drafting** | `gemini-3.8-flash` | ~$0.75 *(intro thru Dec 31, 2026; \$1.50 after)* | ~$3.75 *(intro thru Dec 31, 2026; \$7.50 after)* | Latest Flash generation in Vertex Model Garden; 1M context window |
| **Flagship (optional)** | `gemini-4-hydrogen` / `gemini-4-argon` | Higher tier | Higher tier | Not needed for this copilot; use Flash tiers to govern cost |

**Recommendation for this project:**
- Set `GEMINI_MODEL=gemini-3.5-flash-lite` (or `gemini-3.8-flash`) in `.env` for agents.
- Use `gemini-3.5-flash-lite` for the DeepEval LLM-as-judge to keep evaluation runs fast and cheap.
- Store the exact price table in `src/config.py` with a comment documenting the source for `scripts/golden_signals.py`.

---

## 2. Authentication: Service Account JSON vs. API Key

Our `src/config.py` should support **both** so local dev works with `service_account_key.json` AND an evaluator can run with `GOOGLE_API_KEY`:

### Option A: Local Development with `service_account_key.json` (Vertex AI)
```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service_account_key.json"
export GOOGLE_GENAI_USE_VERTEXAI="true"
export GOOGLE_CLOUD_PROJECT="tantriks-497705"
export GOOGLE_CLOUD_LOCATION="us-central1"
```
**Requirements on GCP:**
1. Vertex AI API (`aiplatform.googleapis.com`) enabled on project `tantriks-497705`.
2. Service account has `roles/aiplatform.user`.
3. **Never commit `service_account_key.json`** — add it to `.gitignore` immediately.

### Option B: Standard Gemini Developer API (`GOOGLE_API_KEY`)
```bash
export GOOGLE_API_KEY="your-key-here"
```

### Unified `ChatGoogleGenerativeAI` Initialization
```python
import os
from google.oauth2 import service_account
from langchain_google_genai import ChatGoogleGenerativeAI

def get_llm(model_name: str | None = None, temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    model = model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() == "true"

    if use_vertex and creds_path and os.path.exists(creds_path):
        creds = service_account.Credentials.from_service_account_file(creds_path)
        return ChatGoogleGenerativeAI(
            model=model,
            temperature=temperature,
            credentials=creds,
            project=os.getenv("GOOGLE_CLOUD_PROJECT"),
            location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
            vertexai=True,
        )

    return ChatGoogleGenerativeAI(
        model=model,
        temperature=temperature,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
```

---

## 3. Rate Limits & Resilience (NFR-04)
- Handle HTTP `429` / `ResourceExhausted` with exponential backoff + jitter (e.g., `tenacity` or `asyncio.sleep`).
- Cap concurrent async calls (`asyncio.Semaphore(3)`) in `scripts/run_eval.py`.
- Use `.with_structured_output(PydanticModel)` on `ChatGoogleGenerativeAI` for every worker boundary.
