from app.phase1 import agents
from app.phase1 import agents_v2
from app.phase1.answer_v2 import (
    compare_entities,
    limit_context_chunks,
    make_sub_queries,
    merge_chunk_hits,
    pedagogy_structure_matches,
    select_mode,
)


def test_mode_rules_cover_compare_exam_and_short_questions():
    assert select_mode("Difference between LAN and WAN for 5 marks") == ("compare", 5)
    assert select_mode("Write a short note on TCP") == ("exam", None)
    assert select_mode("What is a process?") == ("short", None)


def test_explicit_mode_and_marks_override_query_rules():
    assert select_mode(
        "Difference between LAN and WAN for 5 marks",
        requested_mode="exam",
        requested_marks=10,
    ) == ("exam", 10)


def test_compare_entities_remove_mark_request_tail():
    assert compare_entities("Difference between LAN and WAN for 5 marks") == ["LAN", "WAN"]
    assert compare_entities("LAN vs WAN") == ["LAN", "WAN"]


def test_compare_queries_cover_both_terms_and_the_difference():
    queries = make_sub_queries(
        mode="compare",
        topic="LAN vs WAN",
        rewritten_query="LAN WAN comparison",
        entities=["LAN", "WAN"],
    )
    assert len(queries) == 3
    assert "LAN" in queries[0] and "WAN" in queries[1]
    assert "differences" in queries[2]


def test_chunk_hits_deduplicate_using_the_best_distance():
    merged = merge_chunk_hits(
        [
            [{"id": "a", "distance": 0.4}, {"id": "b", "distance": 0.2}],
            [{"id": "a", "distance": 0.1}],
        ]
    )
    assert [chunk["id"] for chunk in merged] == ["a", "b"]
    assert merged[0]["distance"] == 0.1


def test_context_limit_keeps_chunks_inside_character_budget():
    chunks = [
        {"id": f"c{index}", "document": "x" * 500, "metadata": {"file": "notes.md"}}
        for index in range(3)
    ]
    limited = limit_context_chunks(chunks, max_chars=700)
    assert len(limited) == 1
    assert len(limited[0]["document"]) <= 500


def test_pedagogy_rewrite_must_preserve_counts_acronyms_and_citations():
    before = {
        "summary": "LAN carries 10 Mbps.",
        "summary_cites": ["c1"],
        "sections": [
            {
                "type": "points",
                "heading": "Key points",
                "items": [{"text": "LAN carries 10 Mbps.", "cites": ["c1"]}],
            }
        ],
    }
    after = {
        "summary": "LAN carries 10 Mbps.",
        "summary_cites": ["c1"],
        "sections": [
            {
                "type": "points",
                "heading": "Key points",
                "items": [{"text": "LAN carries 20 Mbps.", "cites": ["c1"]}],
            }
        ],
    }
    assert not pedagogy_structure_matches(before, after)


def test_industry_extra_is_explicitly_labeled_capped_and_filtered(monkeypatch):
    monkeypatch.setattr(agents, "INDUSTRY_FALLBACK", "opt_in")
    monkeypatch.setattr(
        agents,
        "chat",
        lambda *args, **kwargs: {
            "bullets": [
                "Teams monitor system behavior and review failures.",
                "Google says this improves reliability.",
                "Teams compare performance by 20 percent.",
                "Operators document recovery steps.",
                "Teams test backups regularly.",
                "Teams separate experimental work from production.",
                "Teams review access rules.",
            ]
        },
    )
    result = agents.industry_extra("Explain network monitoring", "network monitoring")
    assert result["available"]
    assert len(result["bullets"]) == 5
    assert result["label"] == (
        "Extra explanation (AI general knowledge, not from your notes or curated sources). "
        "It may contain mistakes; check your textbook."
    )
    assert all("Google" not in bullet and "20 percent" not in bullet for bullet in result["bullets"])


def test_validation_requests_one_retry_for_incomplete_compare_format(monkeypatch):
    monkeypatch.setattr(
        agents_v2,
        "chat",
        lambda *args, **kwargs: {
            "claims": [
                {"id": 0, "verdict": "supported"},
                {"id": 1, "verdict": "supported"},
            ]
        },
    )
    chunk = {
        "id": "c1",
        "document": "A local area network connects devices in a limited area.",
        "metadata": {"file": "CN_notes.md", "page": 2, "subject": "Computer Networks"},
    }
    answer = {
        "message": None,
        "answer": {
            "summary": "A local area network connects devices in a limited area.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Definition",
                    "items": [
                        {
                            "text": "A local area network connects devices in a limited area.",
                            "cites": ["c1"],
                        }
                    ],
                }
            ],
            "exam_tip": "",
            "key_terms": [],
            "not_covered": [],
        },
        "concept": {"title": "LAN vs WAN", "bullets": []},
        "sources": [],
    }
    result = agents_v2.validation(
        {
            "formatted": answer,
            "eng_chunks": [chunk],
            "eng_draft": {"mode_compliant": False},
            "pedagogy_preserved": True,
            "retries": 0,
            "best_distance": 0.2,
        }
    )
    assert result["validation"]["retry_requested"]
    assert not result["validation"]["passed"]

