"""Student endpoints for grounded study answers and study history."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.auth import require_role
from app.db import connect_db
from app.llm import LocalModelError
from app.phase1.agents import industry_extra
from app.phase1.graph import GRAPH

router = APIRouter(tags=["phase1"])
student_only = require_role("student")


class AskRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    mode: Literal["short", "explain", "exam", "compare"] | None = None
    marks: Literal[2, 5, 10] | None = None
    answer_style: Literal["strict", "enriched"] | None = None


class IndustryExtraRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    topic: str = Field(min_length=1, max_length=200)


class FeedbackRequest(BaseModel):
    event_id: int = Field(gt=0)
    helpful: bool


def _event(value: dict[str, Any]) -> str:
    return f"data: {json.dumps(value, ensure_ascii=False)}\n\n"


def _save_event(user_id: int, query: str, answer: dict[str, Any]) -> int:
    plan = answer.get("_plan", {})
    connection = connect_db()
    try:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO study_events
                    (user_id, ts, query, subject, module, topic, confidence, validation_passed, final_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    datetime.now(UTC).isoformat(),
                    query,
                    plan.get("subject"),
                    plan.get("module"),
                    plan.get("topic"),
                    answer.get("confidence"),
                    int(bool(answer.get("validation", {}).get("passed"))),
                    json.dumps({k: v for k, v in answer.items() if not k.startswith("_")}, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)
    finally:
        connection.close()


def _answer_events(
    user_id: int,
    query: str,
    requested_mode: str | None = None,
    requested_marks: int | None = None,
    answer_style: Literal["strict", "enriched"] | None = None,
):
    started = time.perf_counter()
    style = answer_style or "strict"
    state: dict[str, Any] = {
        "user_id": user_id,
        "query": query,
        "requested_mode": requested_mode,
        "requested_marks": requested_marks,
        "answer_style": style,
        "retries": 0,
    }
    if requested_mode is not None or requested_marks is not None or answer_style is not None:
        # Explicit UI choices must reach the structured answer path even when
        # automatic-mode rollout is still controlled by ANSWER_V2.
        state["answer_v2"] = True
    yield _event({"type": "progress", "step": "Understanding your question…"})
    labels = {
        "retrieve": "Searching your notes…",
        "engineering": "Writing a cited answer…",
        "engineering_retry_1": "Checking a revised answer…",
        "engineering_retry_2": "Checking the final revision…",
        "trend": "Searching local industry notes…",
        "validation": "Checking citations and claims…",
        "validation_retry_1": "Checking revised claims…",
        "validation_retry_2": "Checking final claims…",
    }
    try:
        for update in GRAPH.stream(state, stream_mode="updates"):
            for node, partial in update.items():
                state.update(partial)
                if node in labels:
                    yield _event({"type": "progress", "step": labels[node]})
        answer = dict(state.get("final") or {})
        if not answer:
            raise RuntimeError("The study workflow did not produce an answer.")
        answer["latency_seconds"] = round(time.perf_counter() - started, 2)
        answer["answer_style"] = answer.get("answer_style") or style
        answer["_plan"] = state.get("plan", {})
        event_id = _save_event(user_id, query, answer)
        answer.pop("_plan", None)
        answer["event_id"] = event_id
        yield _event({"type": "final", "answer": answer})
    except LocalModelError as exc:
        yield _event({"type": "error", "message": str(exc)})
    except Exception as exc:
        print(f"Phase 1 request failed ({type(exc).__name__})")
        yield _event({"type": "error", "message": "The local study assistant could not complete this request. Check that Ollama is running and try again."})


@router.post("/ask")
def ask(payload: AskRequest, user: dict[str, Any] = Depends(student_only)) -> StreamingResponse:
    query = payload.query.strip()
    if len(query) < 3:
        raise HTTPException(status_code=422, detail="Enter a question with at least three characters.")
    return StreamingResponse(
        _answer_events(user["id"], query, payload.mode, payload.marks, payload.answer_style),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/industry-extra")
def add_industry_extra(
    payload: IndustryExtraRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, Any]:
    """Return a separate, explicitly requested general-knowledge industry card."""
    try:
        return industry_extra(payload.query.strip(), payload.topic.strip())
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/feedback")
def feedback(payload: FeedbackRequest, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    connection = connect_db()
    try:
        with connection:
            cursor = connection.execute(
                "UPDATE study_events SET helpful = ? WHERE id = ? AND user_id = ?",
                (int(payload.helpful), payload.event_id, user["id"]),
            )
            if cursor.rowcount != 1:
                raise HTTPException(status_code=404, detail="Study answer was not found.")
        return {"status": "saved"}
    finally:
        connection.close()


@router.get("/progress")
def progress(user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    connection = connect_db()
    try:
        rows = connection.execute(
            """
            SELECT id, ts, query, subject, module, topic, confidence, validation_passed, helpful
            FROM study_events WHERE user_id = ? ORDER BY id DESC LIMIT 50
            """,
            (user["id"],),
        ).fetchall()
        return {"events": [dict(row) for row in rows]}
    finally:
        connection.close()


@router.get("/progress/event/{event_id}")
def read_progress_event(event_id: int, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    connection = connect_db()
    try:
        row = connection.execute(
            "SELECT final_json FROM study_events WHERE id = ? AND user_id = ?",
            (event_id, user["id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Study answer was not found.")
        return json.loads(row["final_json"])
    finally:
        connection.close()
