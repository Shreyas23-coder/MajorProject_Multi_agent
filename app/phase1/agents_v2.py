"""Structured answer nodes for Phase 1's opt-in v2 pipeline."""

from __future__ import annotations

import json
import re
from typing import Any

from app.llm import LocalModelError, chat
from app.phase1.answer_v2 import (
    MAX_CONTEXT_CHARS,
    contains_filler,
    limit_context_chunks,
    merge_chunk_hits,
    number_and_acronym_tokens,
    pedagogy_structure_matches,
    section_claims,
)
from app.phase1.retrieval import retrieve_notes, retrieve_syllabus
from app.phase1.vector_store import adjacent_chunks

RELEVANCE_THRESHOLD = 0.55
MAX_REMOVED_SHARE = 0.30
NOT_FOUND_MESSAGE = "Not found in your notes. Try another wording or check your textbook."


def early_exit(state: dict[str, Any]) -> dict[str, Any]:
    plan = state.get("plan", {})
    message = (
        "This study assistant answers questions about the documents in your VTU study library."
        if not plan.get("in_scope")
        else NOT_FOUND_MESSAGE
    )
    final = {
        "message": message,
        "mode": plan.get("mode", "explain"),
        "marks": plan.get("marks"),
        "title": plan.get("topic", ""),
        "answer": {
            "summary": "",
            "sections": [],
            "exam_tip": "",
            "key_terms": [],
            "not_covered": [],
        },
        "concept": {"title": plan.get("topic", ""), "bullets": [], "exam_tip": "", "key_terms": []},
        "industry": {
            "available": False,
            "mode": "local_notes",
            "label": "Not stated in the provided sources.",
        },
        "sources": [],
        "confidence": "low",
        "validation": {"claims_checked": 0, "supported": 0, "removed": 0, "passed": False},
    }
    return {"final": final, "formatted": final}


def retrieve(state: dict[str, Any]) -> dict[str, Any]:
    """Retrieve each planned sub-query, merge hits, and add local neighbors."""
    plan = state["plan"]
    queries = plan.get("sub_queries") or [plan.get("rewritten_query", state.get("query", ""))]
    hits_by_query = [
        retrieve_notes(
            str(query),
            subject=plan.get("subject"),
            module=plan.get("module"),
            k=8,
        )
        for query in queries[:3]
        if str(query).strip()
    ]
    merged = merge_chunk_hits(hits_by_query)
    best_distance = min((float(chunk.get("distance", 1.0)) for chunk in merged), default=1.0)
    eligible = [chunk for chunk in merged if float(chunk.get("distance", 1.0)) <= RELEVANCE_THRESHOLD]
    anchors = eligible[:2]
    neighbors = adjacent_chunks("vtu_notes", anchors, radius=1) if anchors else []
    expanded = merge_chunk_hits([eligible, neighbors])
    context = limit_context_chunks(expanded, max_chars=MAX_CONTEXT_CHARS)

    request_chunks: list[dict[str, Any]] = []
    for index, chunk in enumerate(context, start=1):
        item = dict(chunk)
        item["stored_id"] = str(chunk["id"])
        item["id"] = f"c{index}"
        request_chunks.append(item)

    syllabus_query = " ".join(
        str(value) for value in (plan.get("code"), plan.get("subject"), plan.get("rewritten_query")) if value
    )
    syllabus = retrieve_syllabus(syllabus_query, k=2, course_code=plan.get("code"))
    return {
        "eng_chunks": request_chunks,
        "syllabus_chunks": syllabus,
        "best_distance": best_distance,
    }


def _prompt_rules(mode: str, marks: int | None) -> str:
    if mode == "short":
        return "Give one direct sentence, then at most three short supported points and key terms."
    if mode == "compare":
        return (
            "Include brief definitions for both terms and a comparison table. Keep only rows supported by the notes. "
            "Do not fill unsupported cells with guesses."
        )
    if mode == "exam":
        depth = {2: "two or three", 5: "about five or six", 10: "about eight to ten"}.get(marks, "a concise set of")
        return f"Use a definition and headed points appropriate for a {marks or 'requested'}-mark answer ({depth} points if supported)."
    return "Give a direct answer first, then clear numbered points and a simple example only if the notes include one."


def _sanitize_draft(raw: Any, chunks: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    draft = raw if isinstance(raw, dict) else {}
    valid_ids = {chunk["id"] for chunk in chunks}
    sections: list[dict[str, Any]] = []
    raw_sections = draft.get("sections", [])
    if isinstance(raw_sections, list):
        for raw_section in raw_sections:
            if not isinstance(raw_section, dict):
                continue
            section_type = raw_section.get("type")
            heading = raw_section.get("heading")
            if section_type not in {"definitions", "points", "table"} or not isinstance(heading, str):
                continue
            section: dict[str, Any] = {"type": section_type, "heading": heading.strip()[:100]}
            if section_type == "table":
                columns = raw_section.get("columns", [])
                rows = raw_section.get("rows", [])
                if not isinstance(columns, list) or not 2 <= len(columns) <= 6 or not isinstance(rows, list):
                    continue
                columns = [value.strip()[:80] for value in columns if isinstance(value, str) and value.strip()]
                if len(columns) < 2:
                    continue
                safe_rows = []
                for row in rows:
                    if not isinstance(row, dict) or not isinstance(row.get("cells"), list):
                        continue
                    cells = row["cells"]
                    cites = row.get("cites", [])
                    if (
                        len(cells) != len(columns)
                        or not all(isinstance(cell, str) and cell.strip() for cell in cells)
                        or not isinstance(cites, list)
                    ):
                        continue
                    cites = [value for value in cites if isinstance(value, str) and value in valid_ids]
                    if cites:
                        safe_rows.append({"cells": [cell.strip()[:500] for cell in cells], "cites": list(dict.fromkeys(cites))})
                if safe_rows:
                    section.update({"columns": columns, "rows": safe_rows[:10]})
                    sections.append(section)
            else:
                items = raw_section.get("items", [])
                if not isinstance(items, list):
                    continue
                safe_items = []
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                        continue
                    cites = item.get("cites", [])
                    if not isinstance(cites, list):
                        continue
                    cites = [value for value in cites if isinstance(value, str) and value in valid_ids]
                    if cites and item["text"].strip():
                        safe_items.append({"text": item["text"].strip()[:800], "cites": list(dict.fromkeys(cites))})
                if safe_items:
                    section["items"] = safe_items[:10]
                    sections.append(section)

    if mode == "short":
        remaining = 3
        for section in sections:
            if section["type"] == "table":
                section["rows"] = section["rows"][:remaining]
                remaining -= len(section["rows"])
            else:
                section["items"] = section["items"][:remaining]
                remaining -= len(section["items"])
        sections = [section for section in sections if section.get("items") or section.get("rows")]

    visible_text = " ".join(
        [str(draft.get("summary", ""))]
        + [
            str(value)
            for section in sections
            for value in (
                [cell for row in section.get("rows", []) for cell in row.get("cells", [])]
                if section.get("type") == "table"
                else [item.get("text", "") for item in section.get("items", [])]
            )
        ]
    ).casefold()
    key_terms = draft.get("key_terms", [])
    key_terms = [
        term.strip()[:60]
        for term in key_terms
        if isinstance(term, str) and term.strip() and term.strip().casefold() in visible_text
    ][:8] if isinstance(key_terms, list) else []
    not_covered = draft.get("not_covered", [])
    not_covered = [term.strip()[:120] for term in not_covered if isinstance(term, str) and term.strip()][:8] if isinstance(not_covered, list) else []
    summary = draft.get("summary") if isinstance(draft.get("summary"), str) else ""
    summary = summary.strip()[:600]
    summary_cites = draft.get("summary_cites", [])
    summary_cites = [value for value in summary_cites if isinstance(value, str) and value in valid_ids] if isinstance(summary_cites, list) else []
    if summary and not summary_cites:
        first_item = next(
            (item for section in sections if section.get("items") for item in section["items"]),
            None,
        )
        first_row = next(
            (row for section in sections if section.get("rows") for row in section["rows"]),
            None,
        )
        if first_item:
            summary, summary_cites = first_item["text"], first_item["cites"]
        elif first_row:
            summary, summary_cites = " | ".join(first_row["cells"]), first_row["cites"]
    elif not summary:
        first_item = next(
            (item for section in sections if section.get("items") for item in section["items"]),
            None,
        )
        first_row = next(
            (row for section in sections if section.get("rows") for row in section["rows"]),
            None,
        )
        if first_item:
            summary, summary_cites = first_item["text"], first_item["cites"]
        elif first_row:
            summary, summary_cites = " | ".join(first_row["cells"]), first_row["cites"]
    if not sections:
        summary, summary_cites = "", []
    return {
        "not_found": bool(draft.get("not_found")) or not sections,
        "summary": summary,
        "summary_cites": list(dict.fromkeys(summary_cites)),
        "sections": sections,
        "key_terms": key_terms,
        "not_covered": not_covered,
    }


def engineering(state: dict[str, Any]) -> dict[str, Any]:
    plan = state.get("plan", {})
    chunks = state.get("eng_chunks", [])
    context = [
        {
            "id": chunk["id"],
            "source": chunk["metadata"].get("file"),
            "subject": chunk["metadata"].get("subject"),
            "page": chunk["metadata"].get("page"),
            "heading": chunk["metadata"].get("heading"),
            "text": chunk["document"],
        }
        for chunk in chunks
    ]
    mode = plan.get("mode", "explain")
    marks = plan.get("marks")
    example = {
        "summary": "[one direct sentence supported by a cited chunk]",
        "summary_cites": ["c1"],
        "sections": [
            {
                "type": "points",
                "heading": "Key points",
                "items": [{"text": "[one supported point]", "cites": ["c1"]}],
            }
        ],
        "key_terms": [],
        "not_covered": [],
    }
    previous = state.get("unsupported_claims", [])
    response = chat(
        [
            {
                "role": "system",
                "content": (
                    "You are a VTU study assistant. Answer ONLY from the numbered CONTEXT chunks supplied by the user. "
                    "Return JSON only, with summary, summary_cites, sections, key_terms, and not_covered. "
                    "Every summary, item, and table row must cite one or more chunk ids from the context using `cites`. "
                    "Use only facts directly stated in the chunks. Do not add examples, numbers, definitions, or claims from memory. "
                    "If a requested aspect is missing, name it in not_covered. If nothing relevant is supported, set not_found=true "
                    "and return empty sections. Keep technical terms as written. "
                    f"Selected mode: {mode}; marks: {marks if marks is not None else 'not specified'}. "
                    + _prompt_rules(mode, marks)
                    + " Do not repeat claims that failed the earlier support check: "
                    + json.dumps(previous, ensure_ascii=False)
                    + " Follow this structure-only example; bracketed text is a placeholder, not a fact: "
                    + json.dumps(example, ensure_ascii=False)
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": state.get("query"), "topic": plan.get("topic"), "rewritten_query": plan.get("rewritten_query"), "chunks": context},
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0.2,
        json_mode=True,
    )
    draft = _sanitize_draft(response, chunks, mode)
    definitions = [section for section in draft["sections"] if section.get("type") == "definitions"]
    draft["mode_compliant"] = mode != "compare" or (
        any(section.get("type") == "table" for section in draft["sections"])
        and sum(len(section.get("items", [])) for section in definitions) >= 2
    )
    draft["mode_compliant"] = draft["mode_compliant"] and (mode != "exam" or bool(draft["sections"]))
    return {"eng_draft": draft}


def _exam_tip(mode: str, marks: int | None) -> str:
    if mode == "compare":
        return f"For a {marks or 5}-mark comparison, define each term first, then use a table of the supported aspects."
    if mode == "exam":
        if marks:
            return f"For a {marks}-mark answer, write a definition first, then organize the supported points under headings."
        return "Start with a definition, then organize the supported points under headings."
    if mode == "short":
        return "Write the direct answer first, then add only the supported points you need."
    return "Start with the direct answer, then explain the supported points in order."


def pedagogy(state: dict[str, Any]) -> dict[str, Any]:
    draft = state.get("eng_draft", {})
    plan = state.get("plan", {})
    formatted = {key: value for key, value in draft.items() if key in {"summary", "summary_cites", "sections", "key_terms", "not_covered"}}
    preserved = True
    if plan.get("mode") != "short" and formatted.get("sections"):
        try:
            rewritten = chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "Rewrite only the summary, each item text, and each table cell in simpler English. "
                            "Keep sentences short. Do not change numbers, technical terms, item counts, order, headings, "
                            "columns, key_terms, not_covered, or any citation id. Do not add facts. Return the same JSON shape."
                        ),
                    },
                    {"role": "user", "content": json.dumps(formatted, ensure_ascii=False)},
                ],
                temperature=0.2,
                json_mode=True,
            )
            if isinstance(rewritten, dict) and rewritten.get("key_terms", formatted.get("key_terms")) == formatted.get("key_terms") and rewritten.get("not_covered", formatted.get("not_covered")) == formatted.get("not_covered") and pedagogy_structure_matches(formatted, rewritten):
                formatted = {
                    "summary": str(rewritten.get("summary", formatted["summary"]))[:600],
                    "summary_cites": formatted["summary_cites"],
                    "sections": rewritten["sections"],
                    "key_terms": formatted["key_terms"],
                    "not_covered": formatted["not_covered"],
                }
            else:
                # The original draft remains the output when a rewrite violates D5.
                preserved = True
        except LocalModelError:
            # The original structured draft is safe to use when rewriting fails.
            preserved = True

    chunks = {chunk["id"]: chunk for chunk in state.get("eng_chunks", [])}
    cited_ids = set(formatted.get("summary_cites", []))
    for claim in section_claims(formatted.get("sections", [])):
        cited_ids.update(claim.get("cites", []))
    sources: list[dict[str, Any]] = []
    source_by_key: dict[tuple[str, Any], dict[str, Any]] = {}
    for chunk_id in cited_ids:
        chunk = chunks.get(chunk_id)
        if not chunk:
            continue
        metadata = chunk["metadata"]
        identity = (str(metadata.get("file", "")), metadata.get("page"))
        source_by_key.setdefault(
            identity,
            {
                "id": chunk_id,
                "subject": metadata.get("subject"),
                "code": metadata.get("code"),
                "semester": metadata.get("semester"),
                "module": metadata.get("module"),
                "page": metadata.get("page"),
                "file": metadata.get("file"),
            },
        )
    sources = sorted(source_by_key.values(), key=lambda source: (str(source.get("file") or "").casefold(), int(source.get("page") or 0)))

    def citations_for(ids: list[str]) -> list[str]:
        citations = []
        for chunk_id in ids:
            chunk = chunks.get(chunk_id)
            if not chunk:
                continue
            metadata = chunk["metadata"]
            citations.append(f"{metadata.get('subject', 'Study notes')} · PDF p.{metadata.get('page', '?')}")
        return list(dict.fromkeys(citations))

    legacy_bullets: list[dict[str, Any]] = []
    for section in formatted.get("sections", []):
        if section.get("type") == "table":
            for row in section.get("rows", []):
                text = " · ".join(f"{column}: {cell}" for column, cell in zip(section.get("columns", []), row.get("cells", []), strict=True))
                legacy_bullets.append({"text": text, "citations": citations_for(row.get("cites", []))})
        else:
            for item in section.get("items", []):
                legacy_bullets.append({"text": item["text"], "citations": citations_for(item.get("cites", []))})
    concept_title = str(plan.get("topic", state.get("query", "")))
    industry = state.get("trend_draft") or {
        "available": False,
        "mode": "local_notes",
        "label": "Not stated in the provided sources.",
    }
    exam_tip = _exam_tip(plan.get("mode", "explain"), plan.get("marks"))
    answer = {
        "summary": formatted.get("summary", ""),
        "summary_cites": formatted.get("summary_cites", []),
        "sections": formatted.get("sections", []),
        "exam_tip": exam_tip,
        "key_terms": formatted.get("key_terms", []),
        "not_covered": formatted.get("not_covered", []),
    }
    final = {
        "message": None if legacy_bullets else NOT_FOUND_MESSAGE,
        "mode": plan.get("mode", "explain"),
        "marks": plan.get("marks"),
        "title": concept_title,
        "answer": answer,
        "concept": {
            "title": concept_title,
            "bullets": legacy_bullets,
            "exam_tip": exam_tip,
            "key_terms": answer["key_terms"],
        },
        "industry": industry,
        "sources": sources,
        "confidence": "medium",
        "validation": {"claims_checked": 0, "supported": 0, "removed": 0, "passed": False},
    }
    if state.get("syllabus_chunks"):
        final["syllabus_alignment"] = [
            {
                "subject": chunk["metadata"].get("subject"),
                "code": chunk["metadata"].get("code"),
                "semester": chunk["metadata"].get("semester"),
                "page": chunk["metadata"].get("page"),
                "file": chunk["metadata"].get("file"),
            }
            for chunk in state["syllabus_chunks"]
        ]
    return {"formatted": final, "pedagogy_preserved": preserved}


def _replace_claims(sections: list[dict[str, Any]], removed_ids: set[int]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    claim_number = 0
    for section in sections:
        kept = dict(section)
        if section.get("type") == "table":
            rows = []
            for row in section.get("rows", []):
                claim_number += 1
                if claim_number not in removed_ids:
                    rows.append(row)
            kept["rows"] = rows
        else:
            items = []
            for item in section.get("items", []):
                claim_number += 1
                if claim_number not in removed_ids:
                    items.append(item)
            kept["items"] = items
        if kept.get("items") or kept.get("rows"):
            output.append(kept)
    return output


def validation(state: dict[str, Any]) -> dict[str, Any]:
    final = dict(state.get("formatted", {}))
    answer = dict(final.get("answer", {}))
    sections = [dict(section) for section in answer.get("sections", [])]
    chunks = {chunk["id"]: chunk for chunk in state.get("eng_chunks", [])}
    known_ids = set(chunks)

    claims = section_claims(sections)
    summary = str(answer.get("summary", ""))
    summary_cites = answer.get("summary_cites", [])
    # Keep summary citations internal to the validation payload, not as an API field.
    if summary:
        claims.insert(
            0,
            {
                "id": 0,
                "section_index": -1,
                "item_index": -1,
                "kind": "summary",
                "claim": summary,
                "cites": summary_cites,
            },
        )
    deterministic_failures: set[int] = set()
    payload_claims: list[dict[str, Any]] = []
    for claim in claims:
        claim_id = int(claim["id"])
        text = str(claim.get("claim", ""))
        cite_ids = claim.get("cites", [])
        safe_cites = [cite for cite in cite_ids if isinstance(cite, str) and cite in known_ids] if isinstance(cite_ids, list) else []
        contexts = [str(chunks[cite].get("document", "")) for cite in safe_cites]
        combined_context = "\n".join(contexts)
        item_numbers, item_acronyms = number_and_acronym_tokens(text)
        context_numbers, context_acronyms = number_and_acronym_tokens(combined_context)
        structurally_safe = bool(text.strip()) and bool(safe_cites) and len(safe_cites) == len(cite_ids)
        grounded = (
            all(token in context_numbers for token in item_numbers)
            and all(token in context_acronyms for token in item_acronyms)
        )
        clean = not contains_filler(text) and not re.search(
            r"https?://|\bsource(?:s)?\s*[:=]", text, re.I
        )
        if not (structurally_safe and grounded and clean):
            deterministic_failures.add(claim_id)
        payload_claims.append(
            {
                "id": claim_id,
                "claim": text,
                "cited_chunks": [
                    {
                        "id": cite,
                        "file": chunks[cite]["metadata"].get("file"),
                        "pdf_page": chunks[cite]["metadata"].get("page"),
                        "text": chunks[cite].get("document", ""),
                    }
                    for cite in safe_cites
                ],
            }
        )

    llm_verdicts: dict[int, str] = {}
    if payload_claims:
        try:
            checked = chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "For each claim, use only its cited chunk text. Label it supported, partial, or unsupported. "
                            "Supported means a cited chunk directly states the claim. Return JSON: "
                            "{claims:[{id: integer, verdict: supported|partial|unsupported}]}."
                        ),
                    },
                    {"role": "user", "content": json.dumps({"claims": payload_claims}, ensure_ascii=False)},
                ],
                temperature=0,
                json_mode=True,
            )
            if isinstance(checked, dict) and isinstance(checked.get("claims"), list):
                llm_verdicts = {
                    int(item["id"]): item["verdict"]
                    for item in checked["claims"]
                    if isinstance(item, dict)
                    and isinstance(item.get("id"), int)
                    and item.get("verdict") in {"supported", "partial", "unsupported"}
                }
        except LocalModelError:
            llm_verdicts = {}

    removed_ids = set(deterministic_failures)
    for claim in claims:
        claim_id = int(claim["id"])
        if llm_verdicts.get(claim_id) != "supported":
            removed_ids.add(claim_id)

    # Summary is rendered from supported content. It is removed if its own claim fails.
    summary_removed = 0 in removed_ids
    sections_removed = {claim_id for claim_id in removed_ids if claim_id != 0}
    supported_sections = _replace_claims(sections, sections_removed)
    if summary_removed:
        first_supported = next(
            (item for section in supported_sections for item in section.get("items", [])),
            None,
        )
        first_row = next(
            (row for section in supported_sections for row in section.get("rows", [])),
            None,
        )
        if first_supported:
            summary = first_supported["text"]
            summary_cites = first_supported["cites"]
        elif first_row:
            summary = " | ".join(first_row["cells"])
            summary_cites = first_row["cites"]
        else:
            summary, summary_cites = "", []

    total_claims = len(claims)
    removed_share = len(removed_ids) / max(1, total_claims)
    mode_compliant = bool(state.get("eng_draft", {}).get("mode_compliant", True))
    retry_requested = (
        (bool(removed_ids) and removed_share > MAX_REMOVED_SHARE or not mode_compliant)
        and int(state.get("retries", 0)) == 0
    )

    answer["summary"] = summary
    answer["summary_cites"] = summary_cites
    answer["sections"] = supported_sections
    final["answer"] = answer
    # Preserve the pre-v2 shape for the Ask page until its redesigned renderer ships.
    chunks_by_id = chunks
    legacy_bullets = []
    for section in supported_sections:
        if section.get("type") == "table":
            for row in section.get("rows", []):
                text = " · ".join(
                    f"{column}: {cell}"
                    for column, cell in zip(section.get("columns", []), row.get("cells", []), strict=True)
                )
                citations = []
                for cite in row.get("cites", []):
                    meta = chunks_by_id[cite]["metadata"]
                    citations.append(f"{meta.get('subject', 'Study notes')} · PDF p.{meta.get('page', '?')}")
                legacy_bullets.append({"text": text, "citations": list(dict.fromkeys(citations))})
        else:
            for item in section.get("items", []):
                citations = []
                for cite in item.get("cites", []):
                    meta = chunks_by_id[cite]["metadata"]
                    citations.append(f"{meta.get('subject', 'Study notes')} · PDF p.{meta.get('page', '?')}")
                legacy_bullets.append({"text": item["text"], "citations": list(dict.fromkeys(citations))})
    final["concept"]["bullets"] = legacy_bullets
    validation_result = {
        "claims_checked": len(claims),
        "supported": sum(llm_verdicts.get(int(claim["id"])) == "supported" for claim in claims if int(claim["id"]) not in deterministic_failures),
        "removed": len(removed_ids),
        "passed": (
            not removed_ids
            and bool(state.get("pedagogy_preserved", True))
            and mode_compliant
        ),
        "deterministic_failures": len(deterministic_failures),
        "pedagogy_preserved": bool(state.get("pedagogy_preserved", True)),
        "mode_compliant": mode_compliant,
    }
    final["validation"] = validation_result

    cited_ids: set[str] = set(summary_cites)
    for claim in section_claims(supported_sections):
        cited_ids.update(claim.get("cites", []))
    cited_chunks = [chunks[cite] for cite in cited_ids if cite in chunks]
    final["citation_chunks"] = [
        {
            "id": chunk["id"],
            "subject": chunk["metadata"].get("subject"),
            "file": chunk["metadata"].get("file"),
            "page": chunk["metadata"].get("page"),
            "excerpt": chunk.get("document", ""),
        }
        for chunk in sorted(
            cited_chunks,
            key=lambda item: (
                str(item["metadata"].get("file") or "").casefold(),
                int(item["metadata"].get("page") or 0),
                item["id"],
            ),
        )
    ]
    source_by_page: dict[tuple[str, Any], dict[str, Any]] = {}
    for chunk in cited_chunks:
        metadata = chunk["metadata"]
        key = (str(metadata.get("file", "")), metadata.get("page"))
        source_by_page.setdefault(
            key,
            {
                "subject": metadata.get("subject"),
                "code": metadata.get("code"),
                "semester": metadata.get("semester"),
                "module": metadata.get("module"),
                "page": metadata.get("page"),
                "file": metadata.get("file"),
            },
        )
    final["sources"] = sorted(
        source_by_page.values(),
        key=lambda item: (str(item.get("file") or "").casefold(), int(item.get("page") or 0)),
    )
    retries = int(state.get("retries", 0))
    if retry_requested:
        final["confidence"] = "medium"
    elif not legacy_bullets or len(state.get("eng_chunks", [])) < 3 or removed_ids or not mode_compliant:
        final["confidence"] = "low"
    elif validation_result["passed"] and float(state.get("best_distance", 1.0)) < 0.35:
        final["confidence"] = "high"
    else:
        final["confidence"] = "medium"
    if not legacy_bullets:
        final["message"] = NOT_FOUND_MESSAGE if not removed_ids else "The notes did not support enough of this answer to show it."
    elif removed_ids:
        final["message"] = "Some content was removed because the cited notes did not support it."
    elif not mode_compliant:
        final["message"] = "The notes did not support the requested answer format. Try Explain mode or reword the question."
    return {
        "validation": {**validation_result, "retry_requested": retry_requested},
        "unsupported_claims": [claim["claim"] for claim in claims if int(claim["id"]) in removed_ids],
        "formatted": final,
        "final": final,
    }

