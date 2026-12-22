"""Structured answer nodes for Phase 1's opt-in v2 pipeline."""

from __future__ import annotations

import json
import re
from typing import Any

from app.llm import LocalModelError, chat
from app.phase1.answer_v2 import (
    contains_filler,
    context_limit_for_marks,
    limit_context_chunks,
    merge_chunk_hits,
    number_and_acronym_tokens,
    section_claims,
)
from app.phase1.retrieval import retrieve_notes, retrieve_syllabus
from app.phase1.vector_store import adjacent_chunks

RELEVANCE_THRESHOLD = 0.55
MAX_REMOVED_SHARE = 0.30
MAX_VALIDATION_EVIDENCE_CHARS = 6000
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
            k=12 if plan.get("mode") == "exam" and plan.get("marks") == 10 else 8,
        )
        for query in queries[:3]
        if str(query).strip()
    ]
    merged = merge_chunk_hits(hits_by_query)
    best_distance = min((float(chunk.get("distance", 1.0)) for chunk in merged), default=1.0)
    eligible = [chunk for chunk in merged if float(chunk.get("distance", 1.0)) <= RELEVANCE_THRESHOLD]

    # A multi-part question may retrieve a strong cluster for its first part.
    # Put the best hit from each sub-query first so the context cap does not
    # silently drop evidence for later parts.
    eligible_by_id = {str(chunk["id"]): chunk for chunk in eligible}
    prioritized_ids: list[str] = []
    max_rank = max((len(hits) for hits in hits_by_query), default=0)
    for rank in range(max_rank):
        for hits in hits_by_query:
            ranked_ids = [
                str(hit.get("id", ""))
                for hit in hits
                if str(hit.get("id", "")) in eligible_by_id
            ]
            if rank < len(ranked_ids) and ranked_ids[rank] not in prioritized_ids:
                prioritized_ids.append(ranked_ids[rank])
    prioritized = [eligible_by_id[chunk_id] for chunk_id in prioritized_ids]
    prioritized.extend(chunk for chunk in eligible if str(chunk["id"]) not in prioritized_ids)

    anchors = prioritized[:2]
    neighbors = adjacent_chunks("vtu_notes", anchors, radius=1) if anchors else []
    expanded = merge_chunk_hits([eligible, neighbors])
    expanded_by_id = {str(chunk["id"]): chunk for chunk in expanded}
    prioritized_expanded = [
        expanded_by_id[chunk_id]
        for chunk_id in prioritized_ids
        if chunk_id in expanded_by_id
    ]
    prioritized_set = {str(chunk["id"]) for chunk in prioritized_expanded}
    prioritized_expanded.extend(
        chunk for chunk in expanded if str(chunk["id"]) not in prioritized_set
    )
    max_chars = context_limit_for_marks(plan.get("marks"))
    context = limit_context_chunks(prioritized_expanded, max_chars=max_chars)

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


def _prompt_rules(
    mode: str,
    marks: int | None,
    entities: list[str] | None = None,
    answer_style: str = "strict",
) -> str:
    common = (
        "Use plain English for a VTU student. Keep each sentence short (20 words or fewer) and "
        "retain syllabus terms exactly. Make each item one factual claim and avoid repetition."
    )
    if answer_style == "enriched":
        enriched_common = (
            "Write in a thorough, academic examination style suitable for VTU university exam scoring. "
            "Explain concepts clearly with substantive points, definitions, mechanisms, and examples while retaining syllabus terminology."
        )
        if mode == "short":
            return (
                enriched_common
                + " Give one direct definition, then at most three short supported points blending syllabus notes and general knowledge, along with key terms."
            )
        if mode == "compare":
            terms = entities or ["Term A", "Term B"]
            columns = ["Aspect", *terms]
            return (
                enriched_common
                + f" Add one Definitions section with definitions for each term: {', '.join(terms)}. "
                + f"Then add a comparison table with columns: {json.dumps(columns)}. "
                + "Use syllabus notes as primary authority and fill remaining aspects with accurate general knowledge."
            )
        if mode == "exam":
            depth = {2: "two or three", 5: "five or six", 10: "ten to twelve"}.get(marks, "a comprehensive set of")
            return (
                enriched_common
                + f" Structure this as a high-scoring university examination answer for a {marks or 'requested'}-mark question under 3-5 numbered headings. "
                + f"Aim for {depth} distinct, substantive points. Use syllabus notes (~30%) for core definitions and cited points, and enrich with general AI knowledge (~70%) for comprehensive explanations."
            )
        return (
            enriched_common
            + " Give a direct answer first, then structured headings blending syllabus notes with general AI knowledge."
        )

    if mode == "short":
        return common + " Give one direct definition, then at most three short supported points and key terms."
    if mode == "compare":
        terms = entities or ["Term A", "Term B"]
        columns = ["Aspect", *terms]
        return (
            common
            + f" Add one Definitions section with a cited definition for each term: {', '.join(terms)}. "
            + f"Then add a comparison table with exactly these columns: {json.dumps(columns)}. "
            + "Use a row only when the cited notes support every cell. Never guess a missing cell."
        )
    if mode == "exam":
        depth = {2: "two or three", 5: "about five or six", 10: "ten"}.get(marks, "a concise set of")
        return (
            common
            + f" Start with a definition and use headed points for a {marks or 'requested'}-mark answer. "
            + f"Aim for {depth} distinct points. For 10 marks, include ten when the retrieved notes support ten; never pad or invent."
        )
    return common + " Give a direct answer first, then about four concise numbered points when supported by the notes. Use an example only when the notes include one."


def _clean_excerpt(value: str) -> str:
    value = re.sub(r"(?m)^\s*#+\s*", "", value)
    value = re.sub(r"(?m)^\s*[-*]\s+", "", value)
    value = re.sub(r"[*_]", "", value)
    value = value.replace(chr(96), "")
    return re.sub(r"\s+", " ", value).strip()


def _is_source_excerpt(claim: str, contexts: list[str]) -> bool:
    normalized = _clean_excerpt(claim).casefold()
    return bool(normalized) and any(normalized in _clean_excerpt(context).casefold() for context in contexts)


def _source_sentence_points(chunks: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Extract complete, cited note sentences for an underfilled exam answer."""
    query_terms = _topic_terms(query)
    candidates: list[tuple[int, int, int, dict[str, Any]]] = []
    seen: set[str] = set()
    for chunk_index, chunk in enumerate(chunks):
        chunk_id = chunk.get("id")
        if not isinstance(chunk_id, str) or not chunk_id:
            continue
        document = str(chunk.get("document", ""))
        document = re.sub(r"(?m)^\s*#{1,6}\s+.*$", " ", document)
        document = re.sub(
            r"^\[[^\]]*\|\s*What it is in industry[^\]]*\]\s*", "", document, flags=re.I
        )
        document = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", document)
        document = re.sub(r"\[\[\s*\d+\s*\]\]", "", document)
        document = re.sub(r"(?im)^\s*[-*•]\s*", "", document)
        abbreviation_mark = "\ue000"
        document = re.sub(r"\b(e\.g|i\.e|etc|vs)\.", rf"\1{abbreviation_mark}", document, flags=re.I)
        pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|[\r\n]+", document)
        for sentence_index, piece in enumerate(pieces):
            text = _clean_excerpt(piece).replace(abbreviation_mark, ".")
            if not 25 <= len(text) <= 600 or re.search(r"https?://|\bsource\s*:", text, re.I):
                continue
            normalized = re.sub(r"\W+", " ", text.casefold()).strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            terms = _topic_terms(text)
            overlap = len(query_terms & terms)
            candidates.append((overlap, -chunk_index, -sentence_index, {"text": text, "cites": [chunk_id]}))
    candidates.sort(key=lambda item: (-item[0], -item[1], -item[2]))
    return [item[3] for item in candidates]


def _supplement_supported_points(
    sections: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    query: str,
    *,
    target: int,
    summary: str = "",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Top up a short exam draft only with distinct sentences copied from notes."""
    output = [dict(section) for section in sections]
    visible = [summary]
    visible.extend(claim["claim"] for claim in section_claims(output))
    normalized_visible = {
        re.sub(r"\W+", " ", value.casefold()).strip()
        for value in visible
        if value.strip()
    }
    current_count = len(section_claims(output))
    additions: list[dict[str, Any]] = []
    for candidate in _source_sentence_points(chunks, query):
        if current_count + len(additions) >= target:
            break
        text = candidate["text"]
        normalized = re.sub(r"\W+", " ", text.casefold()).strip()
        if normalized in normalized_visible:
            continue
        terms = _topic_terms(text)
        duplicate = False
        for existing in visible:
            existing_terms = _topic_terms(existing)
            smaller_size = min(len(terms), len(existing_terms))
            if smaller_size >= 5 and len(terms & existing_terms) / smaller_size >= 0.88:
                duplicate = True
                break
        if duplicate:
            continue
        additions.append(candidate)
        normalized_visible.add(normalized)
        visible.append(text)

    if additions:
        points_section = next((section for section in output if section.get("type") == "points"), None)
        if points_section is None:
            points_section = {"type": "points", "heading": "Additional supported points from your notes", "items": []}
            output.append(points_section)
        points_section.setdefault("items", []).extend(additions)
    return output, additions


def _fallback_draft(
    chunks: list[dict[str, Any]], query: str, mode: str, marks: int | None = None
) -> dict[str, Any]:
    """Show several distinct, query-relevant source sentences if generation fails."""
    stopwords = {
        "and", "are", "for", "from", "how", "into", "that", "the", "their",
        "then", "this", "what", "when", "where", "which", "with",
    }
    query_terms = {
        token.casefold()
        for token in re.findall(r"[A-Za-z0-9]+", query)
        if len(token) > 2 and token.casefold() not in stopwords
    }
    candidates: list[tuple[int, int, int, str, str, set[str]]] = []
    for chunk_index, chunk in enumerate(chunks):
        chunk_id = chunk.get("id")
        raw = str(chunk.get("document", ""))
        if not isinstance(chunk_id, str) or not chunk_id or not raw.strip():
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|[\r\n]+", raw):
            text = _clean_excerpt(sentence)
            if not 25 <= len(text) <= 500 or text.startswith("|"):
                continue
            terms = {token.casefold() for token in re.findall(r"[A-Za-z0-9]+", text)}
            overlap = len(query_terms & terms)
            candidates.append((overlap, int(len(text) <= 260), -chunk_index, text, chunk_id, terms))
    if not candidates:
        for chunk_index, chunk in enumerate(chunks):
            chunk_id = chunk.get("id")
            text = _clean_excerpt(str(chunk.get("document", "")))
            if isinstance(chunk_id, str) and chunk_id and text:
                clipped = text[:280].rsplit(" ", 1)[0]
                terms = {token.casefold() for token in re.findall(r"[A-Za-z0-9]+", clipped)}
                candidates.append((0, 0, -chunk_index, clipped, chunk_id, terms))
    if not candidates:
        return {
            "not_found": True,
            "summary": "",
            "summary_cites": [],
            "sections": [],
            "key_terms": [],
            "not_covered": [],
            "mode_compliant": False,
        }
    limits = {2: 3, 5: 6, 10: 10}
    target = limits.get(marks, 3 if mode == "short" else 4 if mode == "explain" else 6)
    pending = candidates[:]
    selected: list[tuple[int, int, int, str, str, set[str]]] = []
    covered_terms: set[str] = set()
    seen_text: set[str] = set()
    while pending and len(selected) < target:
        candidate = max(
            pending,
            key=lambda item: (len(item[5] - covered_terms), item[0], item[1], item[2]),
        )
        pending.remove(candidate)
        normalized = re.sub(r"\W+", " ", candidate[3].casefold()).strip()
        if normalized in seen_text or (selected and not (candidate[5] - covered_terms)):
            continue
        selected.append(candidate)
        seen_text.add(normalized)
        covered_terms.update(candidate[5])
    if not selected:
        selected = [max(candidates, key=lambda item: (item[0], item[1], item[2]))]
    excerpt = selected[0][3]
    items = [{"text": item[3], "cites": [item[4]]} for item in selected]
    return {
        "not_found": False,
        "summary": excerpt,
        "summary_cites": [selected[0][4]],
        "sections": [
            {
                "type": "points",
                "heading": "Supported details from your notes",
                "items": items,
            }
        ],
        "key_terms": [],
        "not_covered": [],
        "mode_compliant": mode != "compare",
        "fallback_excerpt": True,
    }


_COVERAGE_STOPWORDS = {
    "a", "about", "after", "among", "an", "and", "are", "as", "at", "be", "by",
    "can", "could", "does", "for", "from", "give", "how", "in", "into", "is",
    "it", "of", "on", "or", "the", "their", "them", "these", "this", "those",
    "to", "use", "used", "what", "when", "where", "which", "who", "why", "with",
}


def _topic_terms(value: str) -> set[str]:
    terms = {
        token.casefold()
        for token in re.findall(r"[A-Za-z][A-Za-z0-9-]*", value)
        if len(token) > 2 and token.casefold() not in _COVERAGE_STOPWORDS
    }
    if re.search(r"\binter[- ]?process(?:es)?\s+communicat(?:ion|ions)\b", value, re.I):
        terms.add("ipc")
    return terms


def _topic_terms_overlap(query_terms: set[str], answer_terms: set[str]) -> bool:
    return _topic_overlap_count(query_terms, answer_terms) > 0


def _topic_overlap_count(query_terms: set[str], answer_terms: set[str]) -> int:
    return sum(
        any(
            query == answer
            or (len(query) >= 5 and answer.startswith(query[:5]))
            or (len(answer) >= 5 and query.startswith(answer[:5]))
            for answer in answer_terms
        )
        for query in query_terms
    )


def _supporting_excerpt(
    query: str, chunks: list[dict[str, Any]]
) -> tuple[str, str] | None:
    query_terms = _topic_terms(query)
    if not query_terms:
        return None
    candidates: list[tuple[int, int, int, int, int, str, str]] = []
    for chunk_index, chunk in enumerate(chunks):
        chunk_id = chunk.get("id")
        document = str(chunk.get("document", ""))
        if not isinstance(chunk_id, str) or not chunk_id:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|[\r\n]+", document):
            text = _clean_excerpt(sentence)
            if not 25 <= len(text) <= 500 or text.startswith("|"):
                continue
            sentence_terms = _topic_terms(text)
            overlap = _topic_overlap_count(query_terms, sentence_terms)
            if not overlap:
                continue
            explicit_acronym = bool(re.search(r"\bIPC\b", text))
            has_verb = bool(
                re.search(
                    r"\b(?:is|are|was|were|allows?|uses?|used|provides?|may|can|must|means|refers|consists|selects?|causes?|supports?|connects?|covers?|includes?|has|have|works?)\b",
                    text,
                    re.I,
                )
            )
            candidates.append(
                (overlap, int(explicit_acronym), int(has_verb), int(len(text) <= 260), -chunk_index, text, chunk_id)
            )
    if not candidates:
        return None
    _, _, _, _, _, text, chunk_id = max(candidates)
    return text, chunk_id


def _ensure_subquestion_coverage(
    draft: dict[str, Any], chunks: list[dict[str, Any]], sub_questions: list[str]
) -> dict[str, Any]:
    """Preserve a concise, cited source excerpt when generation omits a covered part."""
    result = {
        **draft,
        "sections": [dict(section) for section in draft.get("sections", [])],
        "not_covered": list(draft.get("not_covered", [])),
    }
    visible_text = " ".join(
        [str(result.get("summary", ""))]
        + [str(claim.get("claim", "")) for claim in section_claims(result["sections"])]
    )
    answer_terms = _topic_terms(visible_text)
    additions: list[dict[str, Any]] = []
    for sub_question in sub_questions:
        query_terms = _topic_terms(sub_question)
        if not query_terms or _topic_terms_overlap(query_terms, answer_terms):
            continue
        excerpt = _supporting_excerpt(sub_question, chunks)
        if excerpt:
            text, chunk_id = excerpt
            additions.append({"text": text, "cites": [chunk_id]})
            answer_terms.update(_topic_terms(text))
        elif sub_question not in result["not_covered"]:
            result["not_covered"].append(sub_question)
    if additions:
        result["sections"].append(
            {"type": "points", "heading": "Additional supported details", "items": additions}
        )
    return result


def _sanitize_draft(
    raw: Any,
    chunks: list[dict[str, Any]],
    mode: str,
    marks: int | None = None,
    answer_style: str = "strict",
) -> dict[str, Any]:
    draft = raw if isinstance(raw, dict) else {}
    if "answer" in draft and isinstance(draft["answer"], dict) and "sections" in draft["answer"]:
        draft = draft["answer"]
    valid_ids = {chunk["id"] for chunk in chunks}
    sections: list[dict[str, Any]] = []
    item_limit = (
        {2: 3, 5: 7 if answer_style == "enriched" else 6, 10: 14 if answer_style == "enriched" else 10}.get(marks, 8)
        if mode == "exam"
        else 3 if mode == "short"
        else 8
    )
    remaining_items = item_limit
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
                    raw_cites = row.get("cites", [])
                    if (
                        len(cells) != len(columns)
                        or not all(isinstance(cell, str) and cell.strip() for cell in cells)
                        or not isinstance(raw_cites, list)
                    ):
                        continue
                    cites = [value for value in raw_cites if isinstance(value, str) and value in valid_ids]
                    source = row.get("source", "notes" if cites else "general")
                    if answer_style == "enriched":
                        if source == "general" or not cites:
                            if remaining_items > 0:
                                safe_rows.append({
                                    "cells": [cell.strip()[:500] for cell in cells],
                                    "cites": [],
                                    "source": "general",
                                })
                        else:
                            if remaining_items > 0:
                                safe_rows.append({
                                    "cells": [cell.strip()[:500] for cell in cells],
                                    "cites": list(dict.fromkeys(cites)),
                                    "source": "notes",
                                })
                    else:
                        if cites and remaining_items > 0:
                            row_dict: dict[str, Any] = {
                                "cells": [cell.strip()[:500] for cell in cells],
                                "cites": list(dict.fromkeys(cites)),
                            }
                            if "source" in row:
                                row_dict["source"] = row["source"]
                            safe_rows.append(row_dict)
                if safe_rows:
                    selected_rows = safe_rows[:6]
                    section.update({"columns": columns, "rows": selected_rows})
                    remaining_items -= len(selected_rows)
                    sections.append(section)
            else:
                items = raw_section.get("items", [])
                if not isinstance(items, list):
                    continue
                safe_items = []
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                        continue
                    text = item["text"].strip()[:800]
                    if not text:
                        continue
                    raw_cites = item.get("cites", [])
                    cites = (
                        [value for value in raw_cites if isinstance(value, str) and value in valid_ids]
                        if isinstance(raw_cites, list)
                        else []
                    )
                    source = item.get("source", "notes" if cites else "general")
                    if answer_style == "enriched":
                        if source == "general" or not cites:
                            if remaining_items > 0:
                                safe_items.append({"text": text, "cites": [], "source": "general"})
                        else:
                            if remaining_items > 0:
                                safe_items.append({
                                    "text": text,
                                    "cites": list(dict.fromkeys(cites)),
                                    "source": "notes",
                                })
                    else:
                        if cites and remaining_items > 0:
                            item_dict: dict[str, Any] = {
                                "text": text,
                                "cites": list(dict.fromkeys(cites)),
                            }
                            if "source" in item:
                                item_dict["source"] = item["source"]
                            safe_items.append(item_dict)
                if safe_items:
                    section["items"] = safe_items[:remaining_items]
                    remaining_items -= len(section["items"])
                    sections.append(section)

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
        if answer_style != "enriched":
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
    if not sections and not (answer_style == "enriched" and summary):
        summary, summary_cites = "", []
    return {
        "not_found": not sections and not (answer_style == "enriched" and summary),
        "summary": summary,
        "summary_cites": list(dict.fromkeys(summary_cites)),
        "sections": sections,
        "key_terms": key_terms,
        "not_covered": not_covered,
    }


def _definition_from_notes(entity: str, chunks: list[dict[str, Any]]) -> dict[str, Any] | None:
    relation = re.compile(
        rf"\b{re.escape(entity)}\b(?:\s*\([^)]*\))?\s+(?:is|are|means|covers|connects|refers to|represents)\b",
        re.I,
    )
    for chunk in chunks:
        chunk_id = chunk.get("id")
        if not isinstance(chunk_id, str) or not chunk_id:
            continue
        document = str(chunk.get("document", ""))
        for sentence in re.split(r"(?<=[.!?])\s+|[\r\n]+", document):
            text = _clean_excerpt(sentence)
            if 20 <= len(text) <= 500 and relation.search(text):
                return {"text": text, "cites": [chunk_id]}
    return None


def _ensure_compare_structure(
    draft: dict[str, Any], chunks: list[dict[str, Any]], entities: list[str]
) -> dict[str, Any]:
    """Fill missing compare definitions and a minimal table from exact note sentences."""
    if len(entities) < 2:
        return draft
    sections = draft.get("sections", [])
    definition_section = next(
        (section for section in sections if section.get("type") == "definitions"), None
    )
    definition_items = list(definition_section.get("items", [])) if definition_section else []
    represented = {
        entity.casefold()
        for entity in entities
        if any(re.search(rf"\b{re.escape(entity)}\b", item.get("text", ""), re.I) for item in definition_items)
    }
    exact_definitions: dict[str, dict[str, Any]] = {}
    for entity in entities:
        if entity.casefold() not in represented:
            found = _definition_from_notes(entity, chunks)
            if found:
                exact_definitions[entity] = found
                definition_items.append(found)
    if exact_definitions:
        if definition_section:
            definition_section["items"] = definition_items[:len(entities)]
        else:
            sections.insert(0, {"type": "definitions", "heading": "Definitions", "items": definition_items[:len(entities)]})

    definition_by_entity = {
        entity: next(
            (item for item in definition_items if re.search(rf"\b{re.escape(entity)}\b", item.get("text", ""), re.I)),
            None,
        )
        for entity in entities
    }
    if not any(section.get("type") == "table" for section in sections) and all(definition_by_entity.values()):
        citations = list(dict.fromkeys(
            cite for entity in entities for cite in definition_by_entity[entity].get("cites", [])
        ))
        sections.append(
            {
                "type": "table",
                "heading": "Comparison",
                "columns": ["Aspect", *entities],
                "rows": [{
                    "cells": ["Definition", *[definition_by_entity[entity]["text"] for entity in entities]],
                    "cites": citations,
                }],
            }
        )
    draft["sections"] = sections
    return draft


def _generate_answer(messages: list[dict[str, str]], *, num_predict: int) -> Any:
    try:
        return chat(messages, temperature=0.1, json_mode=True, num_predict=num_predict)
    except LocalModelError:
        return {}


def engineering(state: dict[str, Any]) -> dict[str, Any]:
    plan = state.get("plan", {})
    chunks = state.get("eng_chunks", [])
    char_budget = 8_000
    current_chars = 0
    context = []
    for chunk in chunks:
        doc = str(chunk.get("document", ""))
        remaining = char_budget - current_chars
        if remaining <= 150:
            break
        snippet = doc[:min(len(doc), remaining)]
        current_chars += len(snippet)
        context.append(
            {
                "id": chunk["id"],
                "source": chunk["metadata"].get("file"),
                "subject": chunk["metadata"].get("subject"),
                "page": chunk["metadata"].get("page"),
                "heading": chunk["metadata"].get("heading"),
                "text": snippet,
            }
        )
    mode = plan.get("mode", "explain")
    marks = plan.get("marks")
    sub_questions = plan.get("sub_queries", [])
    if not isinstance(sub_questions, list):
        sub_questions = []
    entities = plan.get("entities", [])
    if not isinstance(entities, list):
        entities = []
    answer_style = state.get("answer_style") or "strict"
    example: dict[str, Any] = {
        "not_found": False,
        "summary": "[one direct sentence supported by a cited chunk]",
        "summary_cites": ["c1"],
        "sections": [],
        "key_terms": [],
        "not_covered": [],
    }
    if answer_style == "enriched":
        if mode == "compare":
            terms = entities or ["Term A", "Term B"]
            example["sections"] = [
                {
                    "type": "definitions",
                    "heading": "Definitions",
                    "items": [
                        {
                            "text": f"[supported definition of {term}]",
                            "cites": [f"c{index}"],
                            "source": "notes",
                        }
                        for index, term in enumerate(terms, start=1)
                    ],
                },
                {
                    "type": "table",
                    "heading": "Comparison",
                    "columns": ["Aspect", *terms],
                    "rows": [
                        {
                            "cells": ["[supported aspect]", *["[supported value]" for _ in terms]],
                            "cites": ["c1", "c2"],
                            "source": "notes",
                        }
                    ],
                },
                {
                    "type": "points",
                    "heading": "Additional context from general knowledge",
                    "items": [
                        {
                            "text": "[general AI knowledge point providing additional helpful context]",
                            "cites": [],
                            "source": "general",
                        }
                    ],
                },
            ]
        elif mode == "exam" and marks == 10:
            example["sections"] = [
                {
                    "type": "points",
                    "heading": "1. Definition & Core Principles",
                    "items": [
                        {"text": "[Syllabus explanation from notes]", "cites": ["c1"], "source": "notes"},
                        {"text": "[Deeper conceptual explanation from AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "2. Perspectives and Architectures",
                    "items": [
                        {"text": "[Core architecture or perspective from notes]", "cites": ["c1"], "source": "notes"},
                        {"text": "[Additional perspective from AI knowledge]", "cites": [], "source": "general"},
                        {"text": "[Extended architectural detail from AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "3. Components and Subfields",
                    "items": [
                        {"text": "[Key component from notes]", "cites": ["c1"], "source": "notes"},
                        {"text": "[Key subfield or algorithm from AI knowledge]", "cites": [], "source": "general"},
                        {"text": "[Technical technique from AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "4. Working Mechanism and Applications",
                    "items": [
                        {"text": "[Step-by-step workflow or cycle from AI knowledge]", "cites": [], "source": "general"},
                        {"text": "[Real-world engineering application from notes or AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
            ]
        elif mode == "exam" and marks == 5:
            example["sections"] = [
                {
                    "type": "points",
                    "heading": "1. Definition & Core Principles",
                    "items": [
                        {"text": "[Syllabus definition from notes]", "cites": ["c1"], "source": "notes"},
                        {"text": "[Conceptual explanation from AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
                {
                    "type": "points",
                    "heading": "2. Key Mechanisms & Details",
                    "items": [
                        {"text": "[Key mechanism from notes]", "cites": ["c1"], "source": "notes"},
                        {"text": "[Additional feature from AI knowledge]", "cites": [], "source": "general"},
                        {"text": "[Practical application from AI knowledge]", "cites": [], "source": "general"},
                    ],
                },
            ]
        else:
            example["sections"] = [
                {
                    "type": "points",
                    "heading": "1. Definition & Core Principles",
                    "items": [{"text": "[one supported point]", "cites": ["c1"], "source": "notes"}],
                },
                {
                    "type": "points",
                    "heading": "2. Additional context from general knowledge",
                    "items": [{"text": "[one general AI knowledge point]", "cites": [], "source": "general"}],
                },
            ]
    elif mode == "compare":
        terms = entities or ["Term A", "Term B"]
        example["sections"] = [
            {
                "type": "definitions",
                "heading": "Definitions",
                "items": [
                    {
                        "text": f"[supported definition of {term}]",
                        "cites": [f"c{index}"],
                    }
                    for index, term in enumerate(terms, start=1)
                ],
            },
            {
                "type": "table",
                "heading": "Comparison",
                "columns": ["Aspect", *terms],
                "rows": [
                    {
                        "cells": ["[supported aspect]", *["[supported value]" for _ in terms]],
                        "cites": ["c1", "c2"],
                    }
                ],
            },
        ]
    else:
        example["sections"] = [
            {
                "type": "points",
                "heading": "Key points",
                "items": [{"text": "[one supported point]", "cites": ["c1"]}],
            }
        ]
    previous = state.get("unsupported_claims", [])
    if mode == "exam":
        item_cap = {2: 3, 5: 7 if answer_style == "enriched" else 6, 10: 12 if answer_style == "enriched" else 10}.get(marks, 8)
        format_limit = f"Do not exceed {item_cap} total supported points."
    elif mode == "short":
        format_limit = "Do not exceed three supported points."
    elif mode == "compare":
        format_limit = "Keep the comparison concise and use no more than six supported table rows."
    else:
        format_limit = "Aim for about four supported points and do not exceed six."

    if answer_style == "enriched":
        system_content = (
            "You are a VTU Engineering Exam Assistant in Enriched mode. "
            "Your task is to write a high-scoring, academic university examination answer for a VTU exam. "
            "Start with the provided CONTEXT chunks from the student's notes as your primary source (~30%). "
            "If the chunks do not cover something essential for a complete, helpful answer, add general knowledge to fill gaps (~70%). "
            "Blend syllabus notes with your deep AI knowledge to create a thorough, well-structured answer. "
            "Return JSON only, with not_found, summary, summary_cites, sections, key_terms, and not_covered. "
            "Every factual point from notes must cite its chunk id in `cites` and set `\"source\": \"notes\"`. "
            "Points from general AI knowledge must have `\"cites\": []`, set `\"source\": \"general\"`, and must not cite a chunk id. "
            "Do not invent false statistics, dates, or company-specific claims from general knowledge. "
            "Answer each supplied sub-question when its answer is supported. Mark a sub-question not_covered only when "
            "neither notes nor general knowledge answer it. "
            "If nothing relevant is supported in notes or general knowledge, set not_found=true and return empty sections. "
            "Keep technical terms as written. Use clear, academic English suitable for a student to write in an exam. "
            "Make each item one clear factual or conceptual point. "
            + format_limit + " "
            f"Selected mode: {mode}; marks: {marks if marks is not None else 'not specified'}; answer style: enriched. "
            + _prompt_rules(mode, marks, entities if mode == "compare" else None, answer_style=answer_style)
            + " Do not repeat claims that failed the earlier support check: "
            + json.dumps(previous, ensure_ascii=False)
            + " Follow this structure-only example; bracketed text is a placeholder, not a fact: "
            + json.dumps(example, ensure_ascii=False)
        )
    else:
        system_content = (
            "You are a VTU study assistant. Synthesize a structured, academic university examination answer "
            "based strictly on the concepts, definitions, and technical details present in the supplied CONTEXT chunks. "
            "Do not copy book prefaces, meta-remarks, or raw sentences verbatim; synthesize the syllabus points into clear headings. "
            "Return JSON only, with not_found, summary, summary_cites, sections, key_terms, and not_covered. "
            "Every summary, item, and table row must cite one or more chunk ids from the context using `cites`. "
            "Use only facts directly grounded in the chunks. Do not invent external numbers or dates. "
            "Answer each supplied sub-question when its answer is supported. Mark a sub-question not_covered only when "
            "the supplied chunks do not answer it. "
            "If nothing relevant is supported, set not_found=true and return empty sections. "
            "Keep technical terms as written. Use clear, academic English suitable for a student to write in an exam. "
            "Make each item one factual or conceptual claim. "
            + format_limit + " "
            f"Selected mode: {mode}; marks: {marks if marks is not None else 'not specified'}. "
            + _prompt_rules(mode, marks, entities if mode == "compare" else None)
            + " Do not repeat claims that failed the earlier support check: "
            + json.dumps(previous, ensure_ascii=False)
            + " Follow this structure-only example; bracketed text is a placeholder, not a fact: "
            + json.dumps(example, ensure_ascii=False)
        )

    user_payload = {
        "question": state.get("query"),
        "topic": plan.get("topic"),
        "rewritten_query": plan.get("rewritten_query"),
        "sub_questions": sub_questions,
        "entities": entities,
        "chunks": context,
    }
    response = _generate_answer(
        [
            {
                "role": "system",
                "content": system_content,
            },
            {
                "role": "user",
                "content": (
                    f"Answer this question in the required JSON schema:\n{json.dumps(user_payload, ensure_ascii=False)}"
                    if answer_style == "enriched"
                    else json.dumps(user_payload, ensure_ascii=False)
                ),
            },
        ],
        num_predict=(
            350 if mode == "short"
            else {
                2: 500,
                5: 1_200 if answer_style == "enriched" else 1_100,
                10: 1_800,
            }.get(marks, 1_000) if mode == "exam"
            else 1_200 if (mode == "compare" and answer_style == "enriched") else 1_000 if mode == "compare"
            else 1_200 if answer_style == "enriched" else 900
        ),
    )
    draft = _sanitize_draft(response, chunks, mode, marks, answer_style=answer_style)
    if mode != "compare" and len(sub_questions) > 1 and answer_style != "enriched":
        draft = _ensure_subquestion_coverage(draft, chunks, sub_questions)
    if not draft["sections"] and chunks:
        draft = _fallback_draft(chunks, str(state.get("query", "")), mode, marks)
    if mode == "compare":
        draft = _ensure_compare_structure(draft, chunks, entities)
        required_definitions = max(2, len(entities))
        draft["mode_compliant"] = (
            any(section.get("type") == "table" for section in draft["sections"])
            and sum(
                len(section.get("items", []))
                for section in draft["sections"]
                if section.get("type") == "definitions"
            ) >= required_definitions
        )
    else:
        claim_count = sum(
            len(section.get("rows", [])) if section.get("type") == "table"
            else len(section.get("items", []))
            for section in draft["sections"]
        )
        minimum = {2: 2, 5: 5, 10: 10}.get(marks, 1)
        draft["mode_compliant"] = (
            mode != "exam"
            or (bool(draft["sections"]) and (claim_count >= minimum or bool(draft["not_covered"])))
        )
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
    # Student-friendly wording belongs in Engineering's prompt. This node only
    # maps the structured answer into the existing response fields.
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

    answer_style = state.get("answer_style") or "strict"
    legacy_bullets: list[dict[str, Any]] = []
    for section in formatted.get("sections", []):
        if section.get("type") == "table":
            for row in section.get("rows", []):
                text = " · ".join(f"{column}: {cell}" for column, cell in zip(section.get("columns", []), row.get("cells", []), strict=True))
                b_item = {"text": text, "citations": citations_for(row.get("cites", []))}
                if row.get("source"):
                    b_item["source"] = row["source"]
                elif not row.get("cites") and answer_style == "enriched":
                    b_item["source"] = "general"
                legacy_bullets.append(b_item)
        else:
            for item in section.get("items", []):
                b_item = {"text": item["text"], "citations": citations_for(item.get("cites", []))}
                if item.get("source"):
                    b_item["source"] = item["source"]
                elif not item.get("cites") and answer_style == "enriched":
                    b_item["source"] = "general"
                legacy_bullets.append(b_item)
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
        "answer_style": answer_style,
    }
    final = {
        "answer_style": answer_style,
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
    llm_verdicts: dict[int, str] = {}
    evidence_by_id: dict[str, str] = {}
    evidence_size = 0
    answer_style = state.get("answer_style") or final.get("answer_style") or "strict"
    for claim in claims:
        claim_id = int(claim["id"])
        text = str(claim.get("claim", ""))
        cite_ids = claim.get("cites", [])
        source = claim.get("source", "notes" if cite_ids else "general")
        clean = not contains_filler(text) and not re.search(
            r"https?://|\bsource(?:s)?\s*[:=]", text, re.I
        )
        if answer_style == "enriched" and (source == "general" or not cite_ids):
            if not text.strip() or not clean:
                deterministic_failures.add(claim_id)
            else:
                llm_verdicts[claim_id] = "supported"
            continue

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
        if not (structurally_safe and grounded and clean):
            deterministic_failures.add(claim_id)
            continue
        if _is_source_excerpt(text, contexts):
            llm_verdicts[claim_id] = "supported"
            continue
        payload_claims.append({"id": claim_id, "claim": text, "cites": safe_cites})
        for cite in safe_cites:
            if cite in evidence_by_id or evidence_size >= MAX_VALIDATION_EVIDENCE_CHARS:
                continue
            document = str(chunks[cite].get("document", ""))
            allowance = MAX_VALIDATION_EVIDENCE_CHARS - evidence_size
            evidence_by_id[cite] = document[:allowance]
            evidence_size += len(evidence_by_id[cite])

    unverified_ids: set[int] = set()
    if payload_claims:
        try:
            checked = chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "For each claim, check only the chunk ids listed in its cites field. The chunks object maps "
                            "those ids to source text. Judge meaning, not exact wording. Use supported only when the cited "
                            "text entails the whole claim; otherwise use partial or unsupported. Return JSON: "
                            "{claims:[{id: integer, verdict: supported|partial|unsupported}]}."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "claims": payload_claims,
                                "chunks": [
                                    {"id": chunk_id, "text": text}
                                    for chunk_id, text in evidence_by_id.items()
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
                temperature=0,
                json_mode=True,
                num_predict=384,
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
            checked = {}
        if not isinstance(checked, dict) or not isinstance(checked.get("claims"), list):
            unverified_ids.update(int(item["id"]) for item in payload_claims)
        else:
            unverified_ids.update(
                int(item["id"])
                for item in payload_claims
                if int(item["id"]) not in llm_verdicts
            )

    removed_ids = set(deterministic_failures)
    for claim in claims:
        claim_id = int(claim["id"])
        if llm_verdicts.get(claim_id) in {"partial", "unsupported"}:
            removed_ids.add(claim_id)

    # Summary is rendered from supported content. It is removed if its own claim fails.
    summary_removed = 0 in removed_ids
    sections_removed = {claim_id for claim_id in removed_ids if claim_id != 0}
    supported_sections = _replace_claims(sections, sections_removed)
    fallback_used = False
    if not supported_sections and state.get("eng_chunks"):
        fallback = _fallback_draft(
            state.get("eng_chunks", []),
            str(state.get("query", "")),
            str(final.get("mode", "explain")),
            final.get("marks"),
        )
        if fallback.get("sections"):
            supported_sections = fallback["sections"]
            summary = fallback["summary"]
            summary_cites = fallback["summary_cites"]
            fallback_used = True

    supplemented_items: list[dict[str, Any]] = []
    answer_marks = final.get("marks")
    if (
        final.get("mode") == "exam"
        and answer_marks in {2, 5, 10}
        and state.get("eng_chunks")
        and answer_style != "enriched"
    ):
        supported_sections, supplemented_items = _supplement_supported_points(
            supported_sections,
            state.get("eng_chunks", []),
            f"{state.get('query', '')} {state.get('plan', {}).get('topic', '')}",
            target=int(answer_marks),
            summary=summary,
        )
        final_item_count = len(section_claims(supported_sections))
        if final_item_count < int(answer_marks):
            if not isinstance(answer.get("not_covered"), list):
                answer["not_covered"] = []
            limitation = (
                f"The retrieved notes support {final_item_count} distinct points for this "
                f"{answer_marks}-mark answer; additional points were not available."
            )
            if limitation not in answer["not_covered"]:
                answer["not_covered"].append(limitation)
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
    incomplete_exam = False
    if final.get("mode") == "exam" and answer_marks in {2, 5, 10}:
        final_item_count = len(section_claims(supported_sections))
        incomplete_exam = final_item_count < int(answer_marks)
        mode_compliant = final_item_count >= int(answer_marks) or bool(answer.get("not_covered"))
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
                    if cite in chunks_by_id:
                        meta = chunks_by_id[cite]["metadata"]
                        citations.append(f"{meta.get('subject', 'Study notes')} · PDF p.{meta.get('page', '?')}")
                b_item: dict[str, Any] = {"text": text, "citations": list(dict.fromkeys(citations))}
                if row.get("source"):
                    b_item["source"] = row["source"]
                elif not citations and answer_style == "enriched":
                    b_item["source"] = "general"
                legacy_bullets.append(b_item)
        else:
            for item in section.get("items", []):
                citations = []
                for cite in item.get("cites", []):
                    if cite in chunks_by_id:
                        meta = chunks_by_id[cite]["metadata"]
                        citations.append(f"{meta.get('subject', 'Study notes')} · PDF p.{meta.get('page', '?')}")
                b_item = {"text": item["text"], "citations": list(dict.fromkeys(citations))}
                if item.get("source"):
                    b_item["source"] = item["source"]
                elif not citations and answer_style == "enriched":
                    b_item["source"] = "general"
                legacy_bullets.append(b_item)
    final["concept"]["bullets"] = legacy_bullets
    has_general_knowledge = any(
        claim.get("source") == "general" or not claim.get("cites")
        for claim in section_claims(supported_sections)
    )
    validation_result = {
        "claims_checked": len(claims) + len(supplemented_items) + (2 if fallback_used else 0),
        "supported": (
            sum(
                llm_verdicts.get(int(claim["id"])) == "supported"
                for claim in claims
                if int(claim["id"]) not in deterministic_failures
            )
            + len(supplemented_items)
            + (2 if fallback_used else 0)
        ),
        "removed": len(removed_ids),
        "unverified": len(unverified_ids),
        "verbatim_fallback": fallback_used,
        "passed": (
            not removed_ids
            and not unverified_ids
            and bool(state.get("pedagogy_preserved", True))
            and mode_compliant
        ),
        "deterministic_failures": len(deterministic_failures),
        "pedagogy_preserved": bool(state.get("pedagogy_preserved", True)),
        "mode_compliant": mode_compliant,
        "has_general_knowledge": has_general_knowledge,
    }
    final["validation"] = validation_result
    final["has_general_knowledge"] = has_general_knowledge
    final["answer_style"] = answer_style
    answer["answer_style"] = answer_style
    answer["has_general_knowledge"] = has_general_knowledge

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
    elif not legacy_bullets or len(state.get("eng_chunks", [])) < 3 or removed_ids or unverified_ids or not mode_compliant:
        final["confidence"] = "low"
    elif validation_result["passed"] and float(state.get("best_distance", 1.0)) < 0.35:
        final["confidence"] = "high"
    else:
        final["confidence"] = "medium"
    if incomplete_exam:
        final["message"] = (
            f"Only {len(legacy_bullets)} distinct points were supported by the retrieved notes "
            f"for this {answer_marks}-mark answer."
        )
    elif not legacy_bullets:
        if state.get("eng_chunks"):
            final["message"] = "Relevant notes were retrieved, but no readable answer passed validation."
        else:
            final["message"] = NOT_FOUND_MESSAGE if not removed_ids else "The notes did not support enough of this answer to show it."
    elif removed_ids:
        final["message"] = "Some content was removed because the cited notes did not support it."
    elif unverified_ids:
        final["message"] = "Some claims could not be fully verified against the cited notes."
    elif not mode_compliant:
        final["message"] = "The notes did not support the requested answer format. Try Explain mode or reword the question."
    return {
        "validation": {**validation_result, "retry_requested": retry_requested},
        "unsupported_claims": [claim["claim"] for claim in claims if int(claim["id"]) in removed_ids],
        "formatted": final,
        "final": final,
    }

