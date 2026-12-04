# LangGraph, Structured Output, Checkpointing & LangMem

> Reference for `langgraph`, `langgraph-checkpoint-sqlite`, and `langmem`.

## 1. Typed State & Structured Output
```python
from typing import Annotated, Literal, TypedDict
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

class SupervisorDecision(BaseModel):
    next: Literal[
        "segmentation_agent",
        "conduct_retrieval_agent",
        "treatment_agent",
        "outreach_agent",
        "approval_gate",
        "clarify_or_escalate",
        "output_guard",
    ]
    reason: str = Field(description="Brief justification for routing")

class CopilotState(TypedDict):
    messages: Annotated[list, add_messages]
    account_id: str
    step_count: int
    next: str
    # ... domain fields
```

Using structured output at node boundaries:
```python
structured_llm = llm.with_structured_output(SupervisorDecision)
decision: SupervisorDecision = await structured_llm.ainvoke(messages)
```

---

## 2. `AsyncSqliteSaver` + `interrupt()` + `Command(resume=...)`
```python
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

async def approval_gate(state: CopilotState):
    if not state.get("requires_approval"):
        return {"approval_status": "n/a"}
    decision = interrupt({
        "account_id": state["account_id"],
        "treatment": state["treatment"],
        "outreach_draft": state["outreach_draft"],
        "question": "Approve over-threshold settlement/write-off? (approve/reject)",
    })
    return {"approval_status": "approved" if decision == "approve" else "rejected"}

async with AsyncSqliteSaver.from_conn_string("data/checkpoints.db") as checkpointer:
    await checkpointer.setup()
    graph = workflow.compile(checkpointer=checkpointer, store=store)
    config = {"configurable": {"thread_id": session_id}, "recursion_limit": 25}

    # First run pauses at interrupt()
    result = await graph.ainvoke(initial_state, config=config)

    # Check if paused
    snap = await graph.aget_state(config)
    if snap.tasks and snap.tasks[0].interrupts:
        # Resume with human input
        result = await graph.ainvoke(Command(resume="approve"), config=config)
```

---

## 3. Long-Term Memory (`langgraph.store` / `langmem`)
- **Short-term memory:** `AsyncSqliteSaver` keyed by `thread_id` (within a session).
- **Long-term / semantic memory:** `InMemoryStore` (backed/persisted to JSON or SQLite for cross-process reload in tests) or `langmem` (`create_manage_memory_tool`, `create_search_memory_tool`) keyed by `namespace=("accounts", account_id)`.
- **Important for `test_memory_persistence.py`:** `InMemoryStore` lives in RAM, so to verify **cross-process** persistence ("tear down graph/process -> reload in session 2 -> recall fact"), persist store records to a local SQLite table or JSON file on write and hydrate on startup.
