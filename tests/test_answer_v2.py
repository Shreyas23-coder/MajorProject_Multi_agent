from types import SimpleNamespace

import pytest

from app import llm
from app.llm import LocalModelError
from app.phase1 import agents
from app.phase1 import agents_v2
from app.phase1.answer_v2 import (
    compare_entities,
    context_limit_for_marks,
    has_topic_evidence,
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


def test_embedded_definition_clause_does_not_make_a_compound_question_short():
    query = "How does process scheduling choose among ready processes, and what is interprocess communication used for?"
    assert select_mode(query) == ("explain", None)
    assert make_sub_queries(
        mode="explain", topic="process scheduling and interprocess communication", rewritten_query=query
    ) == [
        "How does process scheduling choose among ready processes",
        "what is interprocess communication used for?",
    ]


def test_explicit_mode_and_marks_override_query_rules():
    assert select_mode(
        "Difference between LAN and WAN for 5 marks",
        requested_mode="exam",
        requested_marks=10,
    ) == ("exam", 10)
    assert select_mode("What is AI?", requested_marks=5) == ("exam", 5)


@pytest.mark.parametrize(
    ("marks", "expected_items", "expected_tokens", "expected_depth"),
    [
        (2, 3, 500, "two or three"),
        (5, 6, 1_100, "about five or six"),
        (10, 10, 1_800, "ten"),
    ],
)
def test_exam_generation_budget_and_output_limit_follow_selected_marks(
    monkeypatch, marks, expected_items, expected_tokens, expected_depth
):
    captured = {}
    chunk = _chunk(
        "c1",
        "Artificial intelligence uses data and algorithms to perform tasks. "
        "AI systems can learn, reason, represent knowledge, and make decisions.",
    )

    def fake_generate(messages, *, num_predict):
        captured["prompt"] = messages[0]["content"]
        captured["num_predict"] = num_predict
        return {
            "summary": "Artificial intelligence enables machines to perform intelligent tasks.",
            "summary_cites": ["c1"],
            "sections": [{
                "type": "points",
                "heading": "Key points",
                "items": [
                    {"text": f"Supported AI detail {index}.", "cites": ["c1"]}
                    for index in range(1, 11)
                ],
            }],
            "key_terms": [],
            "not_covered": [],
        }

    monkeypatch.setattr(agents_v2, "_generate_answer", fake_generate)
    draft = agents_v2.engineering({
        "query": "What is AI?",
        "plan": {
            "mode": "exam",
            "marks": marks,
            "topic": "artificial intelligence",
            "sub_queries": ["artificial intelligence definition"],
        },
        "eng_chunks": [chunk],
    })["eng_draft"]

    items = draft["sections"][0]["items"]
    assert len(items) == expected_items
    assert captured["num_predict"] == expected_tokens
    assert expected_depth in captured["prompt"]
    assert "Do not exceed 10 total supported points." in captured["prompt"] if marks == 10 else True
    assert draft["mode_compliant"]


def test_ten_mark_generation_fallback_uses_multiple_cited_source_points(monkeypatch):
    chunk = _chunk(
        "c1",
        "Artificial intelligence systems represent knowledge using symbolic structures. "
        "Artificial intelligence can use search algorithms to compare possible states. "
        "Artificial intelligence agents can plan actions to reach a goal. "
        "Artificial intelligence systems can learn patterns from data. "
        "Artificial intelligence can use reasoning to draw conclusions. "
        "Artificial intelligence applications can process language and recognize images. "
        "Artificial intelligence can support decisions using stored knowledge. "
        "Artificial intelligence models can be evaluated against example tasks. "
        "Artificial intelligence systems may combine several methods for a task. "
        "Artificial intelligence can adapt its response when the input changes.",
    )
    monkeypatch.setattr(agents_v2, "_generate_answer", lambda *args, **kwargs: {})

    draft = agents_v2.engineering({
        "query": "What is artificial intelligence?",
        "plan": {
            "mode": "exam",
            "marks": 10,
            "topic": "artificial intelligence",
            "sub_queries": ["artificial intelligence"],
        },
        "eng_chunks": [chunk],
    })["eng_draft"]

    items = draft["sections"][0]["items"]
    assert len(items) >= 8
    assert all(item["cites"] == ["c1"] for item in items)


def test_ten_mark_retrieval_adds_a_broad_second_search():
    queries = make_sub_queries(
        mode="exam",
        marks=10,
        topic="cyber security",
        rewritten_query="What is cyber security?",
    )

    assert queries == [
        "What is cyber security?",
        "cyber security principles components types methods processes applications advantages limitations",
    ]


def test_ai_acronym_expands_for_ten_mark_retrieval():
    queries = make_sub_queries(
        mode="exam",
        marks=10,
        topic="ai",
        rewritten_query="what is ai",
    )

    assert queries[0] == "what is ai"
    assert "artificial intelligence" in queries[1].casefold()


def test_adaptive_context_limit_increases_budget_for_ten_mark_questions():
    assert context_limit_for_marks(10) == 16_000
    assert context_limit_for_marks(5) == 10_000
    assert context_limit_for_marks(2) == 8_000
    assert context_limit_for_marks(None) == 8_000


def test_ten_mark_retrieval_uses_two_queries_and_twelve_results_per_query(monkeypatch):
    requested = []
    monkeypatch.setattr(
        agents_v2,
        "retrieve_notes",
        lambda query, **kwargs: requested.append((query, kwargs["k"])) or [
            _chunk(f"c{len(requested)}", f"Cyber security note {len(requested)} explains a distinct topic.")
        ],
    )
    monkeypatch.setattr(agents_v2, "adjacent_chunks", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    plan = agents.planner({
        "query": "What is cyber security?",
        "answer_v2": True,
        "requested_mode": "exam",
        "requested_marks": 10,
    })["plan"]

    agents_v2.retrieve({"query": "What is cyber security?", "plan": plan})

    assert len(requested) == 2
    assert all(k == 12 for _, k in requested)


@pytest.mark.parametrize(
    ("query", "marks"),
    [
        ("Explain TCP congestion control.", 2),
        ("Describe process scheduling.", 5),
        ("Explain database normalization.", 10),
    ],
)
def test_other_syllabus_topics_keep_the_selected_exam_format(monkeypatch, query, marks):
    captured = {}

    def fake_generate(messages, *, num_predict):
        captured["system"] = messages[0]["content"]
        captured["user"] = messages[1]["content"]
        return {
            "summary": "A direct answer supported by the notes.",
            "summary_cites": ["c1"],
            "sections": [{
                "type": "points",
                "heading": "Key points",
                "items": [
                    {"text": f"Supported explanation {index} for this topic.", "cites": ["c1"]}
                    for index in range(1, 11)
                ],
            }],
            "key_terms": [],
            "not_covered": [],
        }

    monkeypatch.setattr(agents_v2, "_generate_answer", fake_generate)
    agents_v2.engineering({
        "query": query,
        "plan": {
            "mode": "exam",
            "marks": marks,
            "topic": query,
            "sub_queries": [query],
        },
        "eng_chunks": [_chunk("c1", f"Notes about {query}")],
    })

    assert f"marks: {marks}" in captured["system"]
    assert query in captured["user"]


def test_default_explanation_prompt_targets_about_four_supported_points(monkeypatch):
    captured = {}

    def fake_chat(messages, **kwargs):
        captured["prompt"] = messages[0]["content"]
        return {"not_found": False, "bullets": [], "exam_tips": [], "key_terms": []}

    monkeypatch.setattr(agents, "chat", fake_chat)
    agents.engineering({
        "query": "What is AI?",
        "plan": {"rewritten_query": "What is AI?"},
        "eng_chunks": [_chunk("c1", "Artificial intelligence is a field of study.")],
    })
    assert "about four concise factual bullets" in captured["prompt"]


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


def test_compare_structure_uses_supported_definitions_when_model_omits_them():
    chunks = [
        _chunk("c1", "A LAN is a network that connects devices within a small geographical area."),
        _chunk("c2", "A WAN covers a large geographical area and connects multiple LANs."),
    ]
    draft = {
        "summary": "A LAN covers a small area; a WAN covers a large area.",
        "summary_cites": ["c1", "c2"],
        "sections": [{
            "type": "table",
            "heading": "Comparison",
            "columns": ["Aspect", "LAN", "WAN"],
            "rows": [{"cells": ["Coverage", "Small area", "Large area"], "cites": ["c1", "c2"]}],
        }],
    }

    completed = agents_v2._ensure_compare_structure(draft, chunks, ["LAN", "WAN"])

    definitions = next(section for section in completed["sections"] if section["type"] == "definitions")
    assert [item["cites"] for item in definitions["items"]] == [["c1"], ["c2"]]
    assert "LAN is a network" in definitions["items"][0]["text"]
    assert "WAN covers a large geographical area" in definitions["items"][1]["text"]


def test_compare_without_a_model_table_builds_a_cited_definition_table():
    chunks = [
        _chunk("c1", "A LAN is a network that connects devices within a small geographical area."),
        _chunk("c2", "A WAN covers a large geographical area and connects multiple LANs."),
    ]
    draft = {"summary": "", "summary_cites": [], "sections": []}

    completed = agents_v2._ensure_compare_structure(draft, chunks, ["LAN", "WAN"])

    table = next(section for section in completed["sections"] if section["type"] == "table")
    assert table["columns"] == ["Aspect", "LAN", "WAN"]
    assert table["rows"][0]["cells"][0] == "Definition"
    assert table["rows"][0]["cites"] == ["c1", "c2"]


def test_chunk_hits_deduplicate_using_the_best_distance():
    merged = merge_chunk_hits(
        [
            [{"id": "a", "distance": 0.4}, {"id": "b", "distance": 0.2}],
            [{"id": "a", "distance": 0.1}],
        ]
    )
    assert [chunk["id"] for chunk in merged] == ["a", "b"]
    assert merged[0]["distance"] == 0.1


def test_retrieval_preserves_top_evidence_from_each_subquery_under_context_limit(monkeypatch):
    scheduling = []
    for index in range(1, 7):
        chunk = _chunk(f"schedule-{index}", "S" * 2300, page=index)
        chunk["distance"] = 0.30 + index / 1000
        scheduling.append(chunk)
    ipc = _chunk("ipc", "Interprocess communication lets cooperating processes exchange data.", page=47)
    ipc["distance"] = 0.40

    def retrieve_for_query(query, **kwargs):
        return [ipc] if "interprocess" in query.casefold() else scheduling

    monkeypatch.setattr(agents_v2, "retrieve_notes", retrieve_for_query)
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "adjacent_chunks", lambda *args, **kwargs: [])

    result = agents_v2.retrieve(
        {
            "query": "How does process scheduling work, and what is interprocess communication?",
            "plan": {
                "sub_queries": ["process scheduling", "interprocess communication"],
                "rewritten_query": "process scheduling and interprocess communication",
            },
        }
    )

    assert "ipc" in {chunk["stored_id"] for chunk in result["eng_chunks"]}
    assert result["eng_chunks"][0]["stored_id"] == "schedule-1"
    assert result["eng_chunks"][1]["stored_id"] == "ipc"


def test_engineering_prompt_requires_coverage_of_supported_subquestions(monkeypatch):
    captured = {}

    def fake_generate(messages, *, num_predict):
        captured["messages"] = messages
        captured["num_predict"] = num_predict
        return {
            "not_found": False,
            "summary": "IPC allows processes to communicate.",
            "summary_cites": ["c1"],
            "sections": [],
            "key_terms": [],
            "not_covered": [],
        }

    monkeypatch.setattr(agents_v2, "_generate_answer", fake_generate)
    agents_v2.engineering(
        {
            "query": "How does scheduling work, and what is IPC used for?",
            "plan": {
                "mode": "explain",
                "topic": "scheduling and IPC",
                "sub_queries": ["process scheduling", "what is IPC used for"],
            },
            "eng_chunks": [_chunk("c1", "IPC allows processes to communicate.")],
        }
    )

    system_prompt, user_prompt = captured["messages"]
    assert "Answer each supplied sub-question when its answer is supported" in system_prompt["content"]
    assert '"sub_questions": ["process scheduling", "what is IPC used for"]' in user_prompt["content"]


def test_omitted_supported_subquestion_gets_a_cited_source_excerpt():
    draft = {
        "summary": "The CPU scheduler selects a process from the ready queue.",
        "summary_cites": ["c1"],
        "sections": [{
            "type": "points",
            "heading": "Key points",
            "items": [{"text": "The CPU scheduler selects a process.", "cites": ["c1"]}],
        }],
        "not_covered": [],
    }
    ipc = _chunk(
        "c2",
        "Inter-process communications, IPC, occur between processes on the same or separate machines.",
        file="os_notes.pdf.md",
        page=25,
    )
    generic_ipc = _chunk(
        "c1a",
        "Interprocess Communication. Cooperating processes need ways to communicate.",
        file="os_notes.pdf.md",
        page=47,
    )

    completed = agents_v2._ensure_subquestion_coverage(
        draft,
        [_chunk("c1", "The CPU scheduler selects a process from the ready queue."), generic_ipc, ipc],
        ["process scheduling", "what is interprocess communication used for"],
    )

    extra = next(section for section in completed["sections"] if section["heading"] == "Additional supported details")
    assert extra["items"] == [{
        "text": "Inter-process communications, IPC, occur between processes on the same or separate machines.",
        "cites": ["c2"],
    }]
    assert completed["not_covered"] == []

    without_ipc = agents_v2._ensure_subquestion_coverage(
        draft,
        [_chunk("c1", "The CPU scheduler selects a process from the ready queue.")],
        ["what is IPC used for"],
    )
    assert without_ipc["not_covered"] == ["what is IPC used for"]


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


def _chunk(chunk_id: str, text: str, *, file: str = "notes.md", page: int = 3):
    return {
        "id": chunk_id,
        "document": text,
        "distance": 0.2,
        "metadata": {
            "file": file,
            "page": page,
            "subject": "Computer Networks",
            "code": "BCS502",
            "semester": 5,
            "module": 2,
        },
    }


def test_planner_uses_python_rules_for_short_tcp_definition(monkeypatch):
    monkeypatch.setattr(agents, "chat", lambda *args, **kwargs: pytest.fail("planner called the LLM"))

    result = agents.planner({"query": "Define TCP.", "answer_v2": True})

    assert result["plan"]["in_scope"]
    assert result["plan"]["mode"] == "short"
    assert result["plan"]["topic"] == "TCP"
    assert result["plan"]["sub_queries"]


def test_planner_splits_big_o_family_into_focused_queries(monkeypatch):
    monkeypatch.setattr(agents, "chat", lambda *args, **kwargs: pytest.fail("planner called the LLM"))
    query = "How do Big-O, Big-Theta, and Big-Omega describe algorithm performance?"

    plan = agents.planner({"query": query, "answer_v2": True})["plan"]

    assert plan["mode"] == "explain"
    assert plan["sub_queries"] == [
        "Big-O definition and asymptotic bound",
        "Big-Theta definition and asymptotic bound",
        "Big-Omega definition and asymptotic bound",
    ]


def test_compare_entity_rules_cover_differ_from_and_three_item_lists():
    assert compare_entities(
        "What characteristics distinguish the database approach from traditional file processing?"
    ) == ["database approach", "traditional file processing"]
    assert compare_entities(
        "What are binary tree traversals, and how do preorder, inorder, and postorder differ?"
    ) == ["preorder", "inorder", "postorder"]


def test_compare_engineering_emits_table_and_uses_simple_bounded_prompt(monkeypatch):
    captured = {}

    def fake_chat(messages, **kwargs):
        captured["prompt"] = messages[0]["content"]
        captured["kwargs"] = kwargs
        return {
            "summary": "LANs cover small areas; WANs connect larger areas.",
            "summary_cites": ["c1", "c2"],
            "sections": [
                {
                    "type": "definitions",
                    "heading": "Definitions",
                    "items": [
                        {"text": "A LAN connects devices in a limited area.", "cites": ["c1"]},
                        {"text": "A WAN connects devices across a large area.", "cites": ["c2"]},
                    ],
                },
                {
                    "type": "table",
                    "heading": "Comparison",
                    "columns": ["Aspect", "LAN", "WAN"],
                    "rows": [
                        {
                            "cells": ["Coverage", "Limited area", "Large area"],
                            "cites": ["c1", "c2"],
                        }
                    ],
                },
            ],
            "key_terms": ["LAN", "WAN"],
            "not_covered": [],
        }

    monkeypatch.setattr(agents_v2, "chat", fake_chat)
    state = {
        "query": "Difference between LAN and WAN for 5 marks",
        "plan": {
            "mode": "compare",
            "marks": 5,
            "entities": ["LAN", "WAN"],
            "topic": "LAN vs WAN",
            "rewritten_query": "Difference between LAN and WAN for 5 marks",
        },
        "eng_chunks": [
            _chunk("c1", "A LAN connects devices in a limited area.", page=3),
            _chunk("c2", "A WAN connects devices across a large area.", page=4),
        ],
    }

    draft = agents_v2.engineering(state)["eng_draft"]

    assert draft["mode_compliant"]
    assert any(section["type"] == "table" for section in draft["sections"])
    assert "20 words or fewer" in captured["prompt"]
    assert '"Aspect", "LAN", "WAN"' in captured["prompt"]
    assert captured["kwargs"]["num_predict"] == 1_000


def test_pedagogy_formats_without_an_additional_llm_call(monkeypatch):
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: pytest.fail("pedagogy called the LLM"))
    chunk = _chunk("c1", "TCP sends segments between hosts.")
    result = agents_v2.pedagogy(
        {
            "query": "Explain TCP",
            "plan": {"mode": "explain", "topic": "TCP"},
            "eng_chunks": [chunk],
            "eng_draft": {
                "summary": "TCP sends segments between hosts.",
                "summary_cites": ["c1"],
                "sections": [
                    {
                        "type": "points",
                        "heading": "Key point",
                        "items": [{"text": "TCP sends segments between hosts.", "cites": ["c1"]}],
                    }
                ],
                "key_terms": ["TCP"],
                "not_covered": [],
            },
        }
    )

    assert result["pedagogy_preserved"]
    assert result["formatted"]["concept"]["bullets"][0]["text"] == "TCP sends segments between hosts."


def test_binomial_retrieval_with_nine_chunks_survives_generation_failure(monkeypatch):
    query = "How is a binomial probability distribution defined, and what do n and p represent?"
    source_chunks = [
        _chunk(
            f"binomial-{index}",
            "A binomial distribution counts successes in a fixed number of independent trials.",
            file="maths_3_notes.md",
            page=index,
        )
        for index in range(1, 10)
    ]
    monkeypatch.setattr(agents_v2, "retrieve_notes", lambda *args, **kwargs: source_chunks)
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "adjacent_chunks", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: (_ for _ in ()).throw(LocalModelError("offline")))

    retrieved = agents_v2.retrieve(
        {
            "query": query,
            "plan": {
                "sub_queries": [query],
                "rewritten_query": query,
                "subject": "Mathematics for Computer Science",
            },
        }
    )
    assert len(retrieved["eng_chunks"]) == 9
    draft = agents_v2.engineering(
        {"query": query, "plan": {"mode": "explain", "topic": "binomial distribution"}, **retrieved}
    )["eng_draft"]

    assert not draft["not_found"]
    assert draft["fallback_excerpt"]
    assert draft["summary"]
    assert draft["summary_cites"][0] in {chunk["id"] for chunk in retrieved["eng_chunks"]}


def test_validation_error_keeps_cited_answer_and_marks_it_unverified(monkeypatch):
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: (_ for _ in ()).throw(LocalModelError("offline")))
    chunk = _chunk("c1", "The transport layer sends segments from one host to another.")
    claim = "The transport layer moves segments between different hosts."
    answer = {
        "message": None,
        "mode": "explain",
        "concept": {"title": "Transport layer", "bullets": []},
        "answer": {
            "summary": claim,
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Key point",
                    "items": [{"text": claim, "cites": ["c1"]}],
                }
            ],
            "exam_tip": "",
            "key_terms": [],
            "not_covered": [],
        },
        "sources": [],
    }

    result = agents_v2.validation(
        {
            "query": "Explain the transport layer",
            "formatted": answer,
            "eng_chunks": [chunk],
            "eng_draft": {"mode_compliant": True},
            "pedagogy_preserved": True,
            "retries": 1,
            "best_distance": 0.2,
        }
    )

    assert result["final"]["concept"]["bullets"]
    assert "not found" not in result["final"]["message"].casefold()
    assert result["final"]["validation"]["unverified"] == 2
    assert not result["final"]["validation"]["passed"]


def test_ten_mark_validation_adds_ten_distinct_verbatim_note_points(monkeypatch):
    statements = [
        "Cyber security protects connected systems from unauthorized access.",
        "Organizations protect data by applying access controls to important resources.",
        "Security policies explain how staff should handle sensitive information.",
        "Risk reviews help teams identify weaknesses before attackers exploit them.",
        "Network monitoring can reveal unusual activity across connected devices.",
        "Regular updates reduce exposure to known software vulnerabilities.",
        "Backups help restore information after data loss or a destructive attack.",
        "Incident response plans describe actions to take during a security event.",
        "Security awareness training helps users recognize suspicious messages.",
        "Organizations review their controls as systems and threats change.",
    ]
    chunk = _chunk("c1", " ".join(statements), file="CyberSecurity_Notes.md", page=4)
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: pytest.fail("Verbatim note points need no model validation"))
    two_items = [
        {"text": statements[index], "cites": ["c1"]}
        for index in range(2)
    ]
    formatted = {
        "mode": "exam",
        "marks": 10,
        "message": None,
        "concept": {"title": "cyber security", "bullets": []},
        "answer": {
            "summary": statements[0],
            "summary_cites": ["c1"],
            "sections": [{"type": "points", "heading": "Key points", "items": two_items}],
            "exam_tip": "Use clear headings.",
            "key_terms": [],
            "not_covered": [],
        },
        "sources": [],
    }

    result = agents_v2.validation({
        "query": "Explain cyber security for 10 marks",
        "formatted": formatted,
        "eng_chunks": [chunk],
        "eng_draft": {"mode_compliant": False},
        "pedagogy_preserved": True,
        "retries": 1,
        "best_distance": 0.2,
    })

    final_items = result["final"]["answer"]["sections"][0]["items"]
    assert len(final_items) == 10
    assert {item["text"] for item in final_items} == set(statements)
    assert all(item["cites"] == ["c1"] for item in final_items)
    assert result["final"]["validation"]["mode_compliant"]
    assert result["final"]["answer"]["not_covered"] == []


def test_ten_mark_answer_discloses_when_notes_do_not_support_ten_points(monkeypatch):
    statements = [
        "Cyber security protects connected systems from unauthorized access.",
        "Security policies explain how staff should handle sensitive information.",
        "Regular updates reduce exposure to known software vulnerabilities.",
    ]
    chunk = _chunk("c1", " ".join(statements), file="CyberSecurity_Notes.md", page=4)
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: pytest.fail("Verbatim note points need no model validation"))
    formatted = {
        "mode": "exam",
        "marks": 10,
        "message": None,
        "concept": {"title": "cyber security", "bullets": []},
        "answer": {
            "summary": statements[0],
            "summary_cites": ["c1"],
            "sections": [{"type": "points", "heading": "Key points", "items": [
                {"text": statements[0], "cites": ["c1"]},
            ]}],
            "exam_tip": "Use clear headings.",
            "key_terms": [],
            "not_covered": [],
        },
        "sources": [],
    }

    result = agents_v2.validation({
        "query": "Explain cyber security for 10 marks",
        "formatted": formatted,
        "eng_chunks": [chunk],
        "eng_draft": {"mode_compliant": False},
        "pedagogy_preserved": True,
        "retries": 1,
        "best_distance": 0.2,
    })

    final = result["final"]
    assert len(final["answer"]["sections"][0]["items"]) == 3
    assert "additional points were not available" in final["answer"]["not_covered"][-1]
    assert "Only 3 distinct points" in final["message"]


def test_bad_numeric_claim_is_removed_and_cited_excerpt_is_shown(monkeypatch):
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: pytest.fail("unsafe claim reached LLM validation"))
    chunk = _chunk("c1", "A LAN can transfer data at speeds up to 10 Gbps.")
    bad_claim = "A LAN can transfer data at speeds up to 200 Gbps."
    answer = {
        "message": None,
        "mode": "explain",
        "concept": {"title": "LAN speed", "bullets": []},
        "answer": {
            "summary": bad_claim,
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Speed",
                    "items": [{"text": bad_claim, "cites": ["c1"]}],
                }
            ],
            "exam_tip": "",
            "key_terms": [],
            "not_covered": [],
        },
        "sources": [],
    }

    result = agents_v2.validation(
        {
            "query": "LAN transfer speed",
            "formatted": answer,
            "eng_chunks": [chunk],
            "eng_draft": {"mode_compliant": True},
            "pedagogy_preserved": True,
            "retries": 1,
            "best_distance": 0.2,
        }
    )

    final = result["final"]
    assert final["validation"]["verbatim_fallback"]
    assert "200 Gbps" not in final["answer"]["summary"]
    assert "10 Gbps" in final["answer"]["summary"]
    assert {item["id"] for item in final["citation_chunks"]} == {"c1"}
    assert all(bullet["citations"] for bullet in final["concept"]["bullets"])
    assert "not found" not in str(final["message"]).casefold()


def test_industry_trend_returns_qwen_selected_exact_cited_bullets(tmp_path, monkeypatch):
    source_root = tmp_path / "Data" / "trend"
    source_root.mkdir(parents=True)
    (source_root / "network.md").write_text(
        "# Network practice\n\n## Sources\n- https://example.test/network\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(agents, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        agents,
        "retrieve_trend",
        lambda *args, **kwargs: [
            {
                **_chunk(
                    "industry-1",
                    "Organizations use a LAN for local connections and a WAN to connect distant sites.",
                    file="network.md",
                ),
                "metadata": {
                    "file": "network.md",
                    "topic": "LAN and WAN practice",
                    "last_reviewed": "2026-09",
                },
            }
        ],
    )
    captured = {}

    def fake_chat(messages, **kwargs):
        captured["messages"] = messages
        captured["kwargs"] = kwargs
        return {
            "bullets": [
                {
                    "text": "Organizations use a LAN for local connections and a WAN to connect distant sites.",
                    "cites": ["t1"],
                },
                {
                    "text": "Organizations use a LAN for local connections and a WAN to connect distant sites.",
                    "cites": ["t1"],
                },
            ]
        }

    monkeypatch.setattr(agents, "chat", fake_chat)

    result = agents.trend(
        {"query": "Compare LAN and WAN", "plan": {"topic": "LAN vs WAN", "rewritten_query": "LAN WAN"}}
    )["trend_draft"]

    assert result["available"]
    assert result["bullets"] == [{
        "text": "Organizations use a LAN for local connections and a WAN to connect distant sites.",
        "source": "network.md",
    }]
    assert result["summary"].splitlines() == [result["bullets"][0]["text"]]
    assert "Organizations use a LAN" in captured["messages"][1]["content"]
    assert "ONLY the supplied note chunks" in captured["messages"][0]["content"]
    assert captured["kwargs"]["json_mode"]
    assert result["source_urls"] == ["https://example.test/network"]
    assert result["last_reviewed"] == "2026-09"


def test_industry_trend_uses_clean_bullet_fallback_when_qwen_is_unavailable(tmp_path, monkeypatch):
    source_root = tmp_path / "Data" / "trend"
    source_root.mkdir(parents=True)
    (source_root / "cybersecurity.md").write_text("# Cybersecurity\n", encoding="utf-8")
    note = (
        "[Overview of Cybersecurity | What it is in industry] Cybersecurity protects people and systems from attacks [[7]]. "
        "Organizations review security risks and improve their controls over time."
    )
    monkeypatch.setattr(agents, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        agents,
        "retrieve_trend",
        lambda *args, **kwargs: [{
            **_chunk("industry-cyber", note, file="cybersecurity.md"),
            "metadata": {"file": "cybersecurity.md", "topic": "Cybersecurity", "last_reviewed": "2026-10"},
        }],
    )
    monkeypatch.setattr(agents, "chat", lambda *args, **kwargs: (_ for _ in ()).throw(LocalModelError("offline")))

    result = agents.trend({
        "query": "What is cybersecurity?",
        "plan": {"topic": "cybersecurity", "rewritten_query": "What is cybersecurity?"},
    })["trend_draft"]

    assert len(result["bullets"]) == 2
    assert all("[[7]]" not in item["text"] for item in result["bullets"])
    assert result["bullets"][0]["text"].startswith("Cybersecurity protects people")
    assert result["bullets"][1]["text"].startswith("Organizations review security risks")


def test_missing_industry_note_returns_required_local_only_message(monkeypatch):
    monkeypatch.setattr(agents, "retrieve_trend", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents, "chat", lambda *args, **kwargs: pytest.fail("trend called the LLM"))

    result = agents.trend(
        {"query": "Explain photosynthesis", "plan": {"topic": "photosynthesis", "rewritten_query": "photosynthesis"}}
    )["trend_draft"]

    assert not result["available"]
    assert result["summary"] == "Not stated in the provided sources."


def test_off_syllabus_query_is_refused_after_no_note_evidence(monkeypatch):
    from app.phase1.graph import GRAPH

    monkeypatch.setattr(agents_v2, "retrieve_notes", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    state = {"query": "Give me a recipe for biryani.", "answer_v2": True, "retries": 0}

    for update in GRAPH.stream(state, stream_mode="updates"):
        for partial in update.values():
            if isinstance(partial, dict):
                state.update(partial)

    assert "not found in your notes" in state["final"]["message"].casefold()
    assert not state.get("eng_chunks")


def test_v2_dispatch_rejects_chunks_without_a_matching_topic_term():
    recipe_chunk = _chunk("recipe-noise", "db.Students.find().pretty().skip(db.Students.count()-2);")
    weather_chunk = _chunk("weather-noise", "Sai Vidya Institute Bengaluru -560064")

    assert not agents.dispatch({"answer_v2": True, "query": "Give me a recipe for biryani.", "eng_chunks": [recipe_chunk]})["can_answer"]
    assert not agents.dispatch({"answer_v2": True, "query": "What is the current weather in Bengaluru?", "eng_chunks": [weather_chunk]})["can_answer"]


def test_v2_topic_evidence_keeps_acronym_only_tcp_definition():
    chunk = _chunk("tcp", "TCP is a connection-oriented protocol used for reliable delivery.")
    assert has_topic_evidence("Define TCP.", [chunk])
    assert agents.dispatch({"answer_v2": True, "query": "Define TCP.", "eng_chunks": [chunk]})["can_answer"]


def test_lowercase_ai_is_valid_topic_evidence_for_expanded_note_text():
    chunk = _chunk("ai", "Artificial intelligence (AI) is a field of computer science.")

    assert has_topic_evidence("what is ai", [chunk])
    assert agents.dispatch({"answer_v2": True, "query": "what is ai", "eng_chunks": [chunk]})["can_answer"]


def test_lowercase_ai_retrieval_reaches_the_trend_agent(monkeypatch):
    from app.phase1.graph import GRAPH

    chunk = _chunk("ai-1", "Artificial intelligence (AI) is a field of computer science.")
    requested_queries = []
    trend_called = []

    def retrieve_notes(query, **kwargs):
        requested_queries.append(query)
        return [chunk]

    monkeypatch.setattr(agents_v2, "retrieve_notes", retrieve_notes)
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "adjacent_chunks", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "engineering", lambda _state: {"eng_draft": {"bullets": []}})
    monkeypatch.setattr(
        agents,
        "retrieve_trend",
        lambda *args, **kwargs: trend_called.append(True) or [],
    )
    monkeypatch.setattr(agents_v2, "pedagogy", lambda _state: {"formatted": {"answer": {"sections": []}}})
    monkeypatch.setattr(
        agents_v2,
        "validation",
        lambda _state: {"final": {"message": None}, "validation": {"retry_requested": False}},
    )
    state = {
        "query": "what is ai",
        "answer_v2": True,
        "requested_mode": "exam",
        "requested_marks": 10,
        "retries": 0,
    }

    for update in GRAPH.stream(state, stream_mode="updates"):
        for partial in update.values():
            if isinstance(partial, dict):
                state.update(partial)

    assert any("artificial intelligence" in query.casefold() for query in requested_queries)
    assert trend_called
    assert state["final"]["message"] is None


def test_define_tcp_reaches_answer_when_a_relevant_chunk_is_retrieved(monkeypatch):
    from app.phase1.graph import GRAPH

    chunk = _chunk(
        "tcp-1",
        "TCP is a connection-oriented transport protocol that provides reliable, ordered delivery.",
    )
    monkeypatch.setattr(agents_v2, "retrieve_notes", lambda *args, **kwargs: [chunk])
    monkeypatch.setattr(agents_v2, "retrieve_syllabus", lambda *args, **kwargs: [])
    monkeypatch.setattr(agents_v2, "adjacent_chunks", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        agents_v2,
        "chat",
        lambda *args, **kwargs: {
            "summary": "TCP is a connection-oriented transport protocol that provides reliable, ordered delivery.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "definitions",
                    "heading": "Definition",
                    "items": [
                        {
                            "text": "TCP is a connection-oriented transport protocol that provides reliable, ordered delivery.",
                            "cites": ["c1"],
                        }
                    ],
                }
            ],
            "key_terms": ["TCP"],
            "not_covered": [],
        },
    )
    monkeypatch.setattr(agents, "retrieve_trend", lambda *args, **kwargs: [])
    state = {"query": "Define TCP.", "answer_v2": True, "retries": 0}

    for update in GRAPH.stream(state, stream_mode="updates"):
        for partial in update.values():
            if isinstance(partial, dict):
                state.update(partial)

    assert state["final"]["message"] is None
    assert "TCP is a connection-oriented transport protocol" in state["final"]["answer"]["summary"]
    assert state["final"]["citation_chunks"][0]["id"] == "c1"


def test_chat_passes_optional_generation_cap_without_changing_context(monkeypatch):
    captured = {}

    class FakeClient:
        def chat(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))

    monkeypatch.setattr(llm, "_CLIENT", FakeClient())

    assert llm.chat([{"role": "user", "content": "Return JSON"}], json_mode=True, num_predict=321) == {"ok": True}
    assert captured["options"]["num_ctx"] == 4096
    assert captured["options"]["num_predict"] == 321


def test_strict_mode_drops_uncited_claims(monkeypatch):
    chunk = _chunk("c1", "TCP is a connection-oriented transport protocol.")
    monkeypatch.setattr(
        agents_v2,
        "_generate_answer",
        lambda *args, **kwargs: {
            "summary": "TCP is a transport protocol.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Points",
                    "items": [
                        {"text": "TCP is connection-oriented.", "cites": ["c1"]},
                        {"text": "General knowledge point without notes.", "cites": []},
                    ],
                }
            ],
            "key_terms": [],
            "not_covered": [],
        },
    )
    draft = agents_v2.engineering({
        "query": "What is TCP?",
        "answer_style": "strict",
        "plan": {"mode": "explain", "marks": None, "topic": "TCP", "sub_queries": []},
        "eng_chunks": [chunk],
    })["eng_draft"]

    items = draft["sections"][0]["items"]
    assert len(items) == 1
    assert items[0]["text"] == "TCP is connection-oriented."
    assert items[0]["cites"] == ["c1"]


def test_enriched_mode_retains_general_knowledge_and_updates_prompt(monkeypatch):
    captured = {}
    chunk = _chunk("c1", "TCP provides reliable, ordered data delivery.")

    def fake_generate(messages, *, num_predict):
        captured["prompt"] = messages[0]["content"]
        return {
            "summary": "TCP is a core transport protocol.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Key points from your notes",
                    "items": [
                        {"text": "TCP provides reliable, ordered data delivery.", "cites": ["c1"], "source": "notes"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "Additional context from general knowledge",
                    "items": [
                        {"text": "Modern web protocols like HTTP/3 use QUIC instead of TCP.", "cites": [], "source": "general"},
                    ],
                },
            ],
            "key_terms": [],
            "not_covered": [],
        }

    monkeypatch.setattr(agents_v2, "_generate_answer", fake_generate)
    draft = agents_v2.engineering({
        "query": "What is TCP?",
        "answer_style": "enriched",
        "plan": {"mode": "explain", "marks": None, "topic": "TCP", "sub_queries": []},
        "eng_chunks": [chunk],
    })["eng_draft"]

    assert "Enriched mode" in captured["prompt"]
    assert "general knowledge to fill gaps" in captured["prompt"]
    assert len(draft["sections"]) == 2
    note_items = draft["sections"][0]["items"]
    assert len(note_items) == 1
    assert note_items[0]["source"] == "notes"
    assert note_items[0]["cites"] == ["c1"]

    general_items = draft["sections"][1]["items"]
    assert len(general_items) == 1
    assert general_items[0]["source"] == "general"
    assert general_items[0]["cites"] == []


def test_enriched_validation_accepts_general_knowledge_and_rejects_unsupported_note_claims(monkeypatch):
    chunk = _chunk("c1", "A LAN can transfer data at speeds up to 10 Gbps.")
    monkeypatch.setattr(agents_v2, "chat", lambda *args, **kwargs: pytest.fail("unsafe note claim reached LLM"))
    good_note_claim = "A LAN can transfer data at speeds up to 10 Gbps."
    bad_note_claim = "A LAN can transfer data at speeds up to 200 Gbps."
    general_claim = "Modern networks commonly deploy Wi-Fi 6 alongside wired Ethernet."

    formatted = {
        "message": None,
        "mode": "explain",
        "answer_style": "enriched",
        "concept": {"title": "LAN speed", "bullets": []},
        "answer": {
            "summary": good_note_claim,
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Notes",
                    "items": [
                        {"text": good_note_claim, "cites": ["c1"], "source": "notes"},
                        {"text": bad_note_claim, "cites": ["c1"], "source": "notes"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "General knowledge",
                    "items": [
                        {"text": general_claim, "cites": [], "source": "general"},
                    ],
                },
            ],
            "exam_tip": "",
            "key_terms": [],
            "not_covered": [],
        },
        "sources": [],
    }

    result = agents_v2.validation(
        {
            "query": "LAN transfer speed",
            "answer_style": "enriched",
            "formatted": formatted,
            "eng_chunks": [chunk],
            "eng_draft": {"mode_compliant": True},
            "pedagogy_preserved": True,
            "retries": 1,
            "best_distance": 0.2,
        }
    )

    final = result["final"]
    assert final["answer_style"] == "enriched"
    assert final["has_general_knowledge"] is True
    # The bad note claim should be removed
    note_items = final["answer"]["sections"][0]["items"]
    assert len(note_items) == 1
    assert note_items[0]["text"] == good_note_claim
    assert "200 Gbps" not in [item["text"] for item in note_items]

    # The general knowledge claim must be preserved without rejection
    general_items = final["answer"]["sections"][1]["items"]
    assert len(general_items) == 1
    assert general_items[0]["text"] == general_claim
    assert general_items[0]["cites"] == []
    assert general_items[0]["source"] == "general"


def test_ask_request_supports_answer_style():
    from app.phase1.routes import AskRequest

    strict_req = AskRequest(query="What is AI?", answer_style="strict")
    assert strict_req.answer_style == "strict"

    enriched_req = AskRequest(query="What is AI?", answer_style="enriched")
    assert enriched_req.answer_style == "enriched"

    default_req = AskRequest(query="What is AI?")
    assert default_req.answer_style is None


def test_sanitize_draft_unwraps_nested_answer_key():
    raw = {
        "answer": {
            "summary": "AI is the study of intelligent agents.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "Definition",
                    "items": [{"text": "AI creates systems that act rationally.", "cites": ["c1"], "source": "notes"}],
                }
            ],
        }
    }
    chunks = [_chunk("c1", "AI creates systems that act rationally.")]
    sanitized = agents_v2._sanitize_draft(raw, chunks, mode="exam", marks=10, answer_style="enriched")
    assert len(sanitized["sections"]) == 1
    assert sanitized["sections"][0]["heading"] == "Definition"
    assert sanitized["sections"][0]["items"][0]["text"] == "AI creates systems that act rationally."


def test_enriched_mode_does_not_supplement_with_raw_note_sentences(monkeypatch):
    chunk = _chunk("c1", "AI is the simulation of human intelligence.")
    formatted = {
        "mode": "exam",
        "marks": 10,
        "answer_style": "enriched",
        "concept": {"title": "AI", "bullets": [], "exam_tip": "", "key_terms": []},
        "answer": {
            "summary": "AI is the simulation of human intelligence.",
            "summary_cites": ["c1"],
            "sections": [
                {
                    "type": "points",
                    "heading": "1. Definition",
                    "items": [
                        {"text": "AI is the simulation of human intelligence.", "cites": ["c1"], "source": "notes"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "2. General AI Concepts",
                    "items": [
                        {"text": "Modern AI heavily utilizes neural networks and deep learning.", "cites": [], "source": "general"},
                    ],
                },
            ],
            "key_terms": [],
            "not_covered": [],
        },
    }

    supplement_called = False
    def fake_supplement(*args, **kwargs):
        nonlocal supplement_called
        supplement_called = True
        return args[0], []

    monkeypatch.setattr(agents_v2, "_supplement_supported_points", fake_supplement)

    result = agents_v2.validation(
        {
            "query": "What is AI?",
            "answer_style": "enriched",
            "formatted": formatted,
            "eng_chunks": [chunk],
            "eng_draft": {"mode_compliant": True},
            "pedagogy_preserved": True,
            "retries": 1,
            "best_distance": 0.2,
        }
    )

    assert not supplement_called, "In enriched mode, _supplement_supported_points should NOT be called"
    final_sections = result["final"]["answer"]["sections"]
    assert len(final_sections) == 2


