"""LangGraph workflow for the local, citation-grounded study assistant."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.phase1 import agents


class StudyState(TypedDict, total=False):
    user_id: int
    query: str
    answer_v2: bool
    answer_style: str
    requested_mode: str
    requested_marks: int
    plan: dict[str, Any]
    eng_chunks: list[dict[str, Any]]
    syllabus_chunks: list[dict[str, Any]]
    trend_chunks: list[dict[str, Any]]
    best_distance: float
    can_answer: bool
    fanout_complete: bool
    eng_draft: dict[str, Any]
    trend_draft: dict[str, Any]
    formatted: dict[str, Any]
    validation: dict[str, Any]
    unsupported_claims: list[str]
    retries: int
    final: dict[str, Any]


def _after_plan(state: StudyState) -> str:
    return "retrieve" if state.get("plan", {}).get("in_scope") else "early_exit"


def _after_retrieval(state: StudyState) -> str:
    return "answer" if state.get("can_answer") else "early_exit"


def _after_validation(state: StudyState) -> str:
    if state.get("answer_v2"):
        validation = state.get("validation", {})
        return "retry_1" if validation.get("retry_requested") and int(state.get("retries", 0)) == 0 else "done"
    unsupported = state.get("validation", {}).get("unsupported_ids", [])
    if not unsupported:
        return "done"
    return "retry_1" if int(state.get("retries", 0)) == 0 else "retry_2" if int(state.get("retries", 0)) == 1 else "done"


def build_graph() -> Any:
    builder = StateGraph(StudyState)
    builder.add_node("planner", agents.planner)
    builder.add_node("early_exit", agents.early_exit)
    builder.add_node("retrieve", agents.retrieve)
    builder.add_node("dispatch", agents.dispatch)
    # LangGraph emits an empty node update as None in ``stream_mode="updates"``.
    # The SSE route merges every streamed update into a dict, so return an
    # explicit marker to keep the fan-out event mergeable.
    builder.add_node("fanout", lambda _state: {"fanout_complete": True})
    builder.add_node("engineering", agents.engineering)
    builder.add_node("trend", agents.trend)
    builder.add_node("pedagogy", agents.pedagogy)
    builder.add_node("validation", agents.validation)
    builder.add_node("prepare_retry_1", agents.prepare_retry)
    builder.add_node("engineering_retry_1", agents.engineering)
    builder.add_node("pedagogy_retry_1", agents.pedagogy)
    builder.add_node("validation_retry_1", agents.validation)
    builder.add_node("prepare_retry_2", agents.prepare_retry)
    builder.add_node("engineering_retry_2", agents.engineering)
    builder.add_node("pedagogy_retry_2", agents.pedagogy)
    builder.add_node("validation_retry_2", agents.validation)

    builder.add_edge(START, "planner")
    builder.add_conditional_edges(
        "planner", _after_plan, {"retrieve": "retrieve", "early_exit": "early_exit"}
    )
    builder.add_edge("early_exit", END)
    builder.add_edge("retrieve", "dispatch")
    builder.add_conditional_edges(
        "dispatch", _after_retrieval, {"answer": "fanout", "early_exit": "early_exit"}
    )
    builder.add_edge("fanout", "engineering")
    builder.add_edge("fanout", "trend")
    builder.add_edge(["engineering", "trend"], "pedagogy")
    builder.add_edge("pedagogy", "validation")
    builder.add_conditional_edges("validation", _after_validation, {"done": END, "retry_1": "prepare_retry_1", "retry_2": "prepare_retry_2"})

    builder.add_edge("prepare_retry_1", "engineering_retry_1")
    builder.add_edge("engineering_retry_1", "pedagogy_retry_1")
    builder.add_edge("pedagogy_retry_1", "validation_retry_1")
    builder.add_conditional_edges("validation_retry_1", _after_validation, {"done": END, "retry_1": "prepare_retry_1", "retry_2": "prepare_retry_2"})

    builder.add_edge("prepare_retry_2", "engineering_retry_2")
    builder.add_edge("engineering_retry_2", "pedagogy_retry_2")
    builder.add_edge("pedagogy_retry_2", "validation_retry_2")
    builder.add_conditional_edges("validation_retry_2", _after_validation, {"done": END, "retry_1": "prepare_retry_1", "retry_2": "prepare_retry_2"})
    return builder.compile()


GRAPH = build_graph()
