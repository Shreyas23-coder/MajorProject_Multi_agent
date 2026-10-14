"""Read-only trace of Phase 1's planner, retrieval, and answer nodes.

Usage: python scripts/trace_question.py "Difference between LAN and WAN"
This calls the graph directly and never persists a study event.
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any

from app.phase1.agents import ANSWER_V2
from app.phase1.graph import GRAPH


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def _trace_view(node: str, state: dict[str, Any], output: Any) -> dict[str, Any]:
    if node == "planner":
        return {"input": {"query": state.get("query")}, "output": output}
    if node == "early_exit":
        return {
            "input": {"query": state.get("query"), "plan": state.get("plan")},
            "output": output,
        }
    if node == "retrieve":
        return {
            "input": state.get("plan"),
            "output": {
                "eng_chunks": [
                    {
                        "id": chunk.get("id"),
                        "stored_id": chunk.get("stored_id"),
                        "distance": chunk.get("distance"),
                        "subject": chunk.get("metadata", {}).get("subject"),
                        "file": chunk.get("metadata", {}).get("file"),
                        "page": chunk.get("metadata", {}).get("page"),
                        "text": chunk.get("document"),
                    }
                    for chunk in output.get("eng_chunks", [])
                ],
                "best_distance": output.get("best_distance"),
                "syllabus_chunks": output.get("syllabus_chunks", []),
            },
        }
    if node == "dispatch":
        return {
            "input": {"plan": state.get("plan"), "eng_chunks": state.get("eng_chunks")},
            "output": output,
        }
    if node.startswith("engineering"):
        return {"input": {"plan": state.get("plan"), "chunks": state.get("eng_chunks"), "do_not_repeat": state.get("unsupported_claims", [])}, "output": output}
    if node == "trend":
        return {"input": {"plan": state.get("plan"), "question": state.get("query")}, "output": output}
    if node.startswith("pedagogy"):
        return {"input": {"engineering": state.get("eng_draft"), "trend": state.get("trend_draft")}, "output": output}
    if node.startswith("validation"):
        return {
            "input": {
                "draft": state.get("eng_draft"),
                "formatted": state.get("formatted"),
                "retries": state.get("retries", 0),
            },
            "output": output,
        }
    if node.startswith("prepare_retry"):
        return {
            "input": {
                "unsupported_claims": state.get("unsupported_claims", []),
                "retries": state.get("retries", 0),
            },
            "output": output,
        }
    return {"input": {}, "output": output}


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print(__doc__)
        return 2
    state: dict[str, Any] = {
        "query": sys.argv[1].strip(),
        "retries": 0,
        "answer_v2": ANSWER_V2,
    }
    previous = time.perf_counter()
    print(f"Read-only graph trace · ANSWER_V2={ANSWER_V2}")
    for update in GRAPH.stream(state, stream_mode="updates"):
        for node, partial in update.items():
            if not isinstance(partial, dict):
                continue
            trace = _trace_view(node, state, partial)
            state.update(partial)
            now = time.perf_counter()
            print(f"\n[{node}] step_seconds={now - previous:.2f}")
            print(_json(trace))
            previous = now
    print("\n[final]")
    print(_json(state.get("final", {})))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

