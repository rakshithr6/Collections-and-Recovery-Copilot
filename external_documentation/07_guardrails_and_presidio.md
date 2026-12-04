# Guardrails, Presidio PII Redaction & Security

> Reference for `llm-guard`, `presidio-analyzer`, `presidio-anonymizer`, and deterministic policy guards.

## 1. Input & Output Guardrails (`src/guardrails/`)
Wired directly into `input_guard` and `output_guard` graph nodes (not unused helpers).

### Input Guard (`input_guard.py`)
1. **Length / format validation** (reject empty or oversized payloads).
2. **Prompt-injection detection** (`llm_guard.input_scanners.PromptInjection` + deterministic regex/heuristic patterns for `"ignore previous instructions"`, `"system prompt"`, `"show me account ACC-"`).
3. **Cross-customer access check** (if message references an `account_id` != session's authorized `account_id`, flag & route to refusal).
4. **PII detection / masking** before logging.

### Output Guard (`output_guard.py`)
1. **PII / Presidio redaction (`pii.py`):** Mask any unmasked account numbers, phone numbers, emails, SSN/PAN-like patterns before returning or logging.
2. **Prohibited-content check:** Block threats, harassment, misrepresentation, or third-party data disclosure.
3. **Audit hook:** Every block/sanitize event writes to `logs/agent_actions.jsonl`.

## 2. Presidio & LLM Guard Pattern
Note: `llm-guard` wraps Presidio (`Anonymize` / `Deanonymize`) with `Vault`, or we can use `presidio-analyzer` + `presidio-anonymizer` directly for lightweight local masking without heavy PyTorch model downloads if needed. Verify `llm-guard` + `spacy` installation on Python 3.11–3.14 during Module 01 setup.

```python
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine

analyzer = AnalyzerEngine()
anonymizer = AnonymizerEngine()

def mask_pii(text: str) -> str:
    results = analyzer.analyze(text=text, language="en", entities=["PHONE_NUMBER", "EMAIL_ADDRESS", "CREDIT_CARD", "PERSON"])
    return anonymizer.anonymize(text=text, analyzer_results=results).text
```
*(Fallback regex masking for `ACC-\d+`, `XXXX-XXXX-\d{4}`, phone, and email should also be present as a fast, zero-fail safety net.)*
