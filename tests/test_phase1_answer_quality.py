import json

from app import db
from app.phase1 import agents
from app.phase1 import routes


def test_explicit_answer_formats_reach_v2_and_each_mark_count_runs_fresh(monkeypatch):
    monkeypatch.setattr(agents, "ANSWER_V2", False)
    initial_states = []

    class FakeGraph:
        def stream(self, state, *, stream_mode):
            assert stream_mode == "updates"
            initial_states.append(dict(state))
            yield {"planner": {"plan": {"topic": "artificial intelligence"}}}
            yield {"finish": {"final": {
                "mode": "exam",
                "marks": state.get("requested_marks"),
                "concept": {"title": "AI", "bullets": []},
                "answer": {"summary": "A cited test answer.", "sections": []},
                "industry": {"available": False},
                "sources": [],
                "confidence": "medium",
                "validation": {"passed": True},
            }}}

    monkeypatch.setattr(routes, "GRAPH", FakeGraph())
    monkeypatch.setattr(routes, "_save_event", lambda *args, **kwargs: 1)

    outputs = []
    for marks in (2, 5, 10):
        events = list(routes._answer_events(7, "What is AI?", "exam", marks))
        final = json.loads(events[-1][len("data: ") :])
        outputs.append(final["answer"]["marks"])

    assert outputs == [2, 5, 10]
    assert [state["requested_marks"] for state in initial_states] == [2, 5, 10]
    assert all(state["answer_v2"] is True for state in initial_states)
    assert len(initial_states) == 3  # No stored-answer cache can reuse a different mark format.


def test_automatic_request_still_uses_the_answer_v2_feature_flag(monkeypatch):
    monkeypatch.setattr(agents, "ANSWER_V2", False)
    captured = {}

    class FakeGraph:
        def stream(self, state, *, stream_mode):
            captured.update(state)
            yield {"planner": {"plan": {"topic": "AI"}}}
            yield {"finish": {"final": {
                "mode": "explain",
                "concept": {"title": "AI", "bullets": []},
                "industry": {"available": False},
                "sources": [],
                "confidence": "medium",
                "validation": {"passed": True},
            }}}

    monkeypatch.setattr(routes, "GRAPH", FakeGraph())
    monkeypatch.setattr(routes, "_save_event", lambda *args, **kwargs: 1)
    list(routes._answer_events(7, "What is AI?"))

    assert "answer_v2" not in captured
    assert agents.planner(captured)["answer_v2"] is False


def test_missing_legacy_validation_verdict_keeps_the_cited_answer_unverified(monkeypatch):
    chunk = {
        "id": "c1",
        "document": "Artificial intelligence is a field that studies intelligent systems.",
        "metadata": {"file": "ai_notes.md", "page": 15, "subject": "Artificial Intelligence"},
    }
    bullet = {
        "text": "Artificial intelligence is a field that studies intelligent systems.",
        "citations": ["Artificial Intelligence, page 15"],
    }
    formatted = {
        "message": None,
        "concept": {"title": "AI", "bullets": [bullet]},
        "industry": {"available": False},
        "sources": [],
        "confidence": "medium",
    }
    monkeypatch.setattr(agents, "chat", lambda *args, **kwargs: {"claims": []})

    result = agents.validation({
        "formatted": formatted,
        "eng_chunks": [chunk],
        "eng_draft": {"bullets": [{"text": bullet["text"], "chunks": ["c1"]}]},
        "retries": 0,
        "best_distance": 0.2,
    })

    assert result["final"]["concept"]["bullets"] == [bullet]
    assert result["validation"]["unsupported_ids"] == []
    assert result["validation"]["unverified_ids"] == [1]
    assert result["final"]["validation"]["passed"] is False
    assert "could not be fully verified" in result["final"]["message"]


def test_saved_answer_keeps_selected_format_after_reopening_temporary_database():
    db.init_db()
    connection = db.connect_db()
    try:
        with connection:
            cursor = connection.execute(
                "INSERT INTO users (name, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                ("Test Student", "not-a-real-password-hash", "student", "2026-01-01T00:00:00+00:00"),
            )
            user_id = int(cursor.lastrowid)
    finally:
        connection.close()

    answer = {
        "mode": "exam",
        "marks": 10,
        "answer": {
            "summary": "The full structured answer is saved.",
            "sections": [{"type": "points", "heading": "Explanation", "items": [
                {"text": "A supported point from the notes.", "cites": ["c1"]}
            ]}],
        },
        "concept": {"title": "AI", "bullets": [{"text": "A supported point.", "citations": ["AI notes, PDF p.15"]}]},
        "industry": {"available": False},
        "citation_chunks": [{"id": "c1", "subject": "AI", "file": "ai_notes.md", "page": 15}],
        "sources": [{"subject": "AI", "file": "ai_notes.md", "page": 15}],
        "confidence": "high",
        "validation": {"passed": True},
        "_plan": {"topic": "artificial intelligence", "subject": "Artificial Intelligence", "module": 1},
    }
    event_id = routes._save_event(user_id, "What is AI?", answer)

    reopened = db.connect_db()
    try:
        row = reopened.execute(
            "SELECT final_json FROM study_events WHERE id = ? AND user_id = ?",
            (event_id, user_id),
        ).fetchone()
    finally:
        reopened.close()

    saved = json.loads(row["final_json"])
    assert saved["mode"] == "exam"
    assert saved["marks"] == 10
    assert saved["answer"]["sections"][0]["items"][0]["cites"] == ["c1"]
    assert saved["citation_chunks"][0]["page"] == 15
