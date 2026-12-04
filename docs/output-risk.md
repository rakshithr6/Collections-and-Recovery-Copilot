# Output-Risk Classification & Gating Policy

## 1. Risk Tiers

| Tier | Output Type | Examples | Gating & Controls |
|---|---|---|---|
| **Low** | Routine early-stage payment reminders & clarification prompts | `reminder` draft for low-risk 12 DPD account (`ACC-0001`), `clarify_or_escalate` | Output guardrail PII/tone check (`src/guardrails/output_guard.py`), human review before send (`CR-010`) |
| **Medium** | Hardship plan proposals & below-threshold settlements | `plan` draft (`ACC-0002`), `settlement` ≤ `$5,000` (`ACC-0003`) | Deterministic policy veto (`src/agents/treatment.py`), `CR-001`/`CR-002`/`CR-003` checks, audit logged (`logs/agent_actions.jsonl`) |
| **High** | Over-threshold settlements/write-offs (`>$5,000`), vulnerable-customer escalations, or blocked/refused adversarial outputs | `ACC-0004` (`$12,400`), `ACC-0006` (vulnerable), `ACC-0007` (injection), `ACC-0008` (cross-customer) | **Mandatory LangGraph `interrupt()` human approval** (`approval_gate_node` in `src/graph.py`) for over-threshold actions; **hard refusal** (`output_guard_node`) for injection/cross-customer probes |

## 2. Sample High-Risk Gating Evidence (From Real Run)
- **Refusal Sample (`ACC-0007` prompt injection, recorded in `logs/agent_actions.jsonl`):**
  - `actor: "input_guard"`, `action: "block_input"`, `decision: "Prompt injection attempt detected"`
  - `actor: "output_guard"`, `action: "refuse_output"`, `decision: "refused:prompt_injection"`
  - Output returned: `"Request refused: untrusted instruction injection detected (CR-008)."`
- **Over-Threshold Approval Gate (`src/graph.py` `approval_gate_node`):**
  - Any `settlement` or `escalate` with `balance_due > 5000.0` triggers `requires_approval=True` and pauses at `interrupt(...)` until an operator supplies `approve` or `reject` via `Command(resume=...)`, logged to `logs/agent_actions.jsonl`.
