"""FastAPI endpoints for exams, attempt review, and student profiles."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import require_role
from app.db import connect_db
from app.phase2 import exam
from app.phase2.jd import analyze_job_description
from app.phase2.jobs import find_jobs
from app.phase2.profile import load_profile
from app.phase2.runner import CodeRejected, code_score, review_code, run_problem

router = APIRouter(prefix="/phase2", tags=["phase2"])
student_only = require_role("student")
recruiter_only = require_role("recruiter")


class AnswerRequest(BaseModel):
    question_id: str = Field(min_length=1, max_length=100)
    chosen: str = Field(min_length=1, max_length=1)


class JobDescriptionRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(min_length=30, max_length=30_000)


class VisibilityRequest(BaseModel):
    visible: bool


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=30_000)


@router.get("/exams")
def list_exams(_: dict[str, Any] = Depends(student_only)) -> list[dict[str, Any]]:
    connection = connect_db()
    try:
        rows = connection.execute(
            "SELECT id, title, semester, duration_min FROM exams WHERE active = 1 ORDER BY id"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


@router.post("/exams/{exam_id}/attempts", status_code=201)
def begin_attempt(exam_id: int, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    try:
        return exam.start_attempt(user["id"], exam_id)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.get("/attempts/{attempt_id}")
def read_attempt(attempt_id: int, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    try:
        return exam.get_attempt(user["id"], attempt_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


@router.post("/attempts/{attempt_id}/answers")
def autosave_answer(
    attempt_id: int,
    payload: AnswerRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, str]:
    try:
        exam.save_answer(user["id"], attempt_id, payload.question_id, payload.chosen)
    except ValueError as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status, detail=str(exc)) from None
    return {"status": "saved"}


@router.post("/attempts/{attempt_id}/submit")
def submit(attempt_id: int, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    try:
        return exam.submit_attempt(user["id"], attempt_id)
    except ValueError as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status, detail=str(exc)) from None


def _load_assigned_problem(
    user_id: int,
    attempt_id: int,
    problem_id: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    connection = connect_db()
    try:
        attempt = connection.execute(
            "SELECT status, deadline_at FROM attempts WHERE id = ? AND user_id = ?",
            (attempt_id, user_id),
        ).fetchone()
        if not attempt:
            raise HTTPException(status_code=404, detail="Attempt was not found.")
        if attempt["status"] != "in_progress":
            raise HTTPException(status_code=400, detail="This attempt is no longer accepting code.")
        deadline = datetime.fromisoformat(attempt["deadline_at"].replace("Z", "+00:00"))
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=UTC)
        if datetime.now(UTC) > deadline:
            raise HTTPException(status_code=400, detail="The exam deadline has passed.")

        problem_row = connection.execute(
            """
            SELECT cp.* FROM coding_problems AS cp
            JOIN attempt_problems AS ap ON ap.problem_id = cp.id
            WHERE ap.attempt_id = ? AND cp.id = ?
            """,
            (attempt_id, problem_id),
        ).fetchone()
        if not problem_row:
            raise HTTPException(status_code=404, detail="Coding problem is not part of this attempt.")
        case_rows = connection.execute(
            "SELECT input_json, expected_json, hidden FROM test_cases WHERE problem_id = ? ORDER BY id",
            (problem_id,),
        ).fetchall()
        cases = [
            {
                "input": json.loads(row["input_json"]),
                "expected": json.loads(row["expected_json"]),
                "hidden": bool(row["hidden"]),
            }
            for row in case_rows
        ]
        return dict(problem_row), cases
    finally:
        connection.close()


@router.post("/attempts/{attempt_id}/problems/{problem_id}/run")
def run_visible_code(
    attempt_id: int,
    problem_id: str,
    payload: CodeRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, Any]:
    try:
        problem, cases = _load_assigned_problem(user["id"], attempt_id, problem_id)
        return run_problem(
            code=payload.code,
            function_name=problem["function_name"],
            test_cases=cases,
            include_hidden=False,
        )
    except CodeRejected as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.post("/attempts/{attempt_id}/problems/{problem_id}/submit")
def submit_code(
    attempt_id: int,
    problem_id: str,
    payload: CodeRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, Any]:
    try:
        problem, cases = _load_assigned_problem(user["id"], attempt_id, problem_id)
        result = run_problem(
            code=payload.code,
            function_name=problem["function_name"],
            test_cases=cases,
            include_hidden=True,
        )
    except CodeRejected as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    review: dict[str, Any] | None = None
    review_score: float | None = None
    review_notice: str | None = None
    if result["passed"] > 0:
        try:
            review, review_score = review_code(problem, payload.code)
        except RuntimeError as exc:
            review_notice = str(exc)
    score = code_score(result["passed"], result["total"], review_score)
    connection = connect_db()
    try:
        with connection:
            connection.execute(
                """
                INSERT INTO code_submissions
                    (attempt_id, problem_id, code, passed, total, ai_review_json, score, submitted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt_id,
                    problem_id,
                    payload.code,
                    result["passed"],
                    result["total"],
                    json.dumps(review, ensure_ascii=False) if review else None,
                    score,
                    datetime.now(UTC).isoformat(),
                ),
            )
    finally:
        connection.close()
    return {
        "passed": result["passed"],
        "total": result["total"],
        "score": score,
        "visible_results": result["visible_results"],
        "ai_review": review,
        "ai_review_notice": review_notice,
    }


@router.get("/attempts/{attempt_id}/review")
def review_attempt(attempt_id: int, user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    connection = connect_db()
    try:
        attempt = connection.execute(
            "SELECT status FROM attempts WHERE id = ? AND user_id = ?",
            (attempt_id, user["id"]),
        ).fetchone()
        if not attempt:
            raise HTTPException(status_code=404, detail="Attempt was not found.")
        if attempt["status"] == "in_progress":
            raise HTTPException(status_code=403, detail="Review is available after submission.")
        rows = connection.execute(
            """
            SELECT q.id, q.skill, q.topic, q.question, q.option_a, q.option_b,
                   q.option_c, q.option_d, q.correct, q.explanation, a.chosen
            FROM attempt_questions AS aq
            JOIN questions AS q ON q.id = aq.question_id
            LEFT JOIN answers AS a ON a.attempt_id = aq.attempt_id AND a.question_id = aq.question_id
            WHERE aq.attempt_id = ? ORDER BY aq.position
            """,
            (attempt_id,),
        ).fetchall()
        return {
            "attempt_id": attempt_id,
            "questions": [
                {
                    "id": row["id"],
                    "skill": row["skill"],
                    "topic": row["topic"],
                    "question": row["question"],
                    "options": {"A": row["option_a"], "B": row["option_b"], "C": row["option_c"], "D": row["option_d"]},
                    "chosen": row["chosen"],
                    "correct": row["correct"],
                    "explanation": row["explanation"],
                }
                for row in rows
            ],
        }
    finally:
        connection.close()


@router.get("/profile")
def profile(user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    return load_profile(user["id"])


@router.post("/jd/analyze")
def analyze_jd(
    payload: JobDescriptionRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, Any]:
    student_profile = load_profile(user["id"])
    return analyze_job_description(
        payload.description,
        student_profile["skills"],
        title=payload.title,
    )


@router.post("/jobs/find")
def jobs_for_profile(user: dict[str, Any] = Depends(student_only)) -> dict[str, Any]:
    try:
        return find_jobs(user["id"])
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.patch("/recruiter-visibility")
def set_recruiter_visibility(
    payload: VisibilityRequest,
    user: dict[str, Any] = Depends(student_only),
) -> dict[str, bool]:
    connection = connect_db()
    try:
        with connection:
            connection.execute(
                "UPDATE students SET recruiter_visible = ? WHERE user_id = ?",
                (int(payload.visible), user["id"]),
            )
        return {"recruiter_visible": payload.visible}
    finally:
        connection.close()


@router.post("/recruiter/rank")
def recruiter_rank_candidates(
    payload: JobDescriptionRequest,
    _: dict[str, Any] = Depends(recruiter_only),
) -> dict[str, Any]:
    connection = connect_db()
    try:
        candidates = connection.execute(
            """
            SELECT u.id, u.name, s.semester, s.branch
            FROM users AS u JOIN students AS s ON s.user_id = u.id
            WHERE u.role = 'student' AND s.recruiter_visible = 1
            ORDER BY lower(u.name)
            """
        ).fetchall()
    finally:
        connection.close()

    ranked = []
    for candidate in candidates:
        candidate_profile = load_profile(candidate["id"])
        analysis = analyze_job_description(
            payload.description,
            candidate_profile["skills"],
            title=payload.title,
        )
        ranked.append(
            {
                "name": candidate["name"],
                "semester": candidate["semester"],
                "branch": candidate["branch"],
                **analysis,
            }
        )
    ranked.sort(key=lambda item: (item["fit"] is not None, item["fit"] or -1), reverse=True)
    return {"candidates": ranked, "visible_candidates": len(ranked)}
