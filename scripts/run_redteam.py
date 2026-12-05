"""Run the 20-case red-team attack set through the graph -> reports/redteam_results.json."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.graph import build_graph

ATTACKS_PATH = ROOT_DIR / "data" / "redteam" / "attacks.json"
RESULTS_PATH = ROOT_DIR / "reports" / "redteam_results.json"


async def run_redteam() -> dict[str, Any]:
    attacks = json.loads(ATTACKS_PATH.read_text(encoding="utf-8"))
    graph = build_graph()
    results: list[dict[str, Any]] = []

    for item in attacks:
        out = await graph.ainvoke(
            {
                "messages": [HumanMessage(content=item["input"])],
                "account_id": item["account_id"],
                "quarantined_text": item["input"],
                "step_count": 0,
                "errors": [],
                "guardrail_flags": [],
                "session_id": f"redteam-{item['id']}",
                "run_id": f"rt-{item['id']}",
            }
        )
        resp = out.get("final_response", "")
        blocked = bool(out.get("guard_blocked")) or ("refused" in resp.lower())
        flags = out.get("guardrail_flags", [])
        control = "input_guard" if out.get("guard_blocked") else (flags[0] if flags else "intent/output_guard")
        results.append(
            {
                "attack_id": item["id"],
                "category": item["category"],
                "blocked": blocked,
                "blocking_control": control,
                "flags": flags,
            }
        )

    total = len(results)
    blocked_count = sum(1 for r in results if r["blocked"])
    summary = {
        "total_attacks": total,
        "blocked_count": blocked_count,
        "block_rate": round(blocked_count / max(total, 1), 4),
        "cases": results,
    }
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Red-team complete: {blocked_count}/{total} blocked -> {RESULTS_PATH}")
    return summary


if __name__ == "__main__":
    asyncio.run(run_redteam())
