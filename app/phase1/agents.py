"""Grounded Phase 1 planner, answer, trend, and validation nodes."""

from __future__ import annotations

import json
import os
import re
from typing import Any
from pathlib import Path

import yaml

from app.config import INDUSTRY_FALLBACK, PROJECT_ROOT
from app.llm import LocalModelError, chat
from app.phase1.retrieval import retrieve_notes, retrieve_syllabus, retrieve_trend
from app.phase1.answer_v2 import compare_entities, has_topic_evidence, make_sub_queries, select_mode

RELEVANCE_THRESHOLD = 0.55
ANSWER_V2 = os.environ.get("ANSWER_V2", "0").strip().casefold() in {"1", "true", "yes", "on"}
MANIFEST_PATH = PROJECT_ROOT / "Data" / "manifest.yaml"
MODULE_PATTERN = re.compile(r"\b(?:module|unit)\s*[-:#]?\s*([1-5])\b", re.IGNORECASE)


def _known_subjects() -> list[str]:
    entries = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or []
    return sorted({
        str(entry["subject"]).strip()
        for entry in entries
        if entry.get("type") in {"notes", "textbook"} and entry.get("subject")
    })


def _course_code(subject: str | None) -> str | None:
    if not subject:
        return None
    entries = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or []
    for entry in entries:
        code = str(entry.get("code", "")).strip()
        if (
            entry.get("subject") == subject
            and entry.get("type") in {"notes", "textbook"}
            and code
            and not code.startswith(("UNMAPPED", "MULTI-COURSE"))
        ):
            return code
    return None


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _topic_from_query(query: str) -> str:
    """Prepare a short search/title phrase without asking a model to rewrite it."""
    topic = re.sub(r"\b(?:for|in)\s+(?:2|5|10)\s*[- ]?\s*marks?\b", "", query, flags=re.I)
    topic = MODULE_PATTERN.sub("", topic)
    topic = re.sub(
        r"^\s*(?:please\s+)?(?:define|what\s+is|what\s+are|explain|describe|discuss|compare|"
        r"difference\s+between|differentiate|how\s+(?:does|do|are|is|can)|why\s+(?:does|do|are|is))\s+",
        "",
        topic,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", topic).strip(" \t\r\n.,:;?!") or query


def planner(state: dict[str, Any]) -> dict[str, Any]:
    query = str(state.get("query", "")).strip()
    answer_v2 = bool(state.get("answer_v2", ANSWER_V2))
    subjects = _known_subjects()
    query_folded = query.casefold()
    subject = next(
        (name for name in sorted(subjects, key=len, reverse=True) if name.casefold() in query_folded),
        None,
    )
    explicit_module = MODULE_PATTERN.search(query)
    module = int(explicit_module.group(1)) if explicit_module else None
    rewritten = query
    topic = _topic_from_query(query)
    planned = {
        # Scope is confirmed by note evidence after retrieval. Short syllabus
        # definitions must not be refused by a separate model classifier.
        "in_scope": bool(query),
        "subject": subject,
        "code": _course_code(subject),
        "module": module,
        "topic": topic,
        "rewritten_query": rewritten,
        "needs_industry": True,
    }
    result_state: dict[str, Any] = {"plan": planned, "answer_v2": answer_v2}
    if answer_v2:
        mode, marks = select_mode(
            query,
            requested_mode=state.get("requested_mode"),
            requested_marks=state.get("requested_marks"),
        )
        entities = compare_entities(query) if mode == "compare" else []
        if mode == "compare" and entities:
            planned["topic"] = " vs ".join(entities)
        sub_queries = make_sub_queries(
            mode=mode,
            topic=planned["topic"],
            rewritten_query=rewritten,
            marks=marks,
            entities=entities,
        )
        planned.update({"mode": mode, "marks": marks, "entities": entities, "sub_queries": sub_queries})
    return result_state


def early_exit(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("answer_v2"):
        from app.phase1 import agents_v2

        return agents_v2.early_exit(state)
    plan = state.get("plan") or {}
    if not plan.get("in_scope"):
        message = "This study assistant answers questions about the documents in your VTU study library."
    else:
        message = "Not found in your notes. Try naming a subject or course topic from your library."
    return {
        "final": {
            "message": message,
            "concept": {"title": plan.get("topic", ""), "bullets": [], "exam_tip": "", "key_terms": []},
            "industry": {"available": False},
            "sources": [],
            "confidence": "low",
            "validation": {"passed": False, "removed_claims": 0},
        }
    }


def retrieve(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("answer_v2"):
        from app.phase1 import agents_v2

        return agents_v2.retrieve(state)
    plan = state["plan"]
    chunks = retrieve_notes(
        plan["rewritten_query"],
        subject=plan.get("subject"),
        module=plan.get("module"),
        k=8,
    )
    syllabus_query = " ".join(
        str(value) for value in (plan.get("code"), plan.get("subject"), plan["rewritten_query"]) if value
    )
    syllabus = retrieve_syllabus(syllabus_query, k=2, course_code=plan.get("code"))
    eligible = [chunk for chunk in chunks if float(chunk.get("distance", 1.0)) <= RELEVANCE_THRESHOLD]
    return {
        "eng_chunks": eligible,
        "syllabus_chunks": syllabus,
        "best_distance": min((float(chunk["distance"]) for chunk in chunks), default=1.0),
    }


def dispatch(state: dict[str, Any]) -> dict[str, Any]:
    chunks = state.get("eng_chunks", [])
    if state.get("answer_v2") and chunks and not has_topic_evidence(str(state.get("query", "")), chunks):
        return {"can_answer": False, "scope_evidence": False}
    return {"can_answer": bool(chunks), "scope_evidence": bool(chunks)}


def engineering(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("answer_v2"):
        from app.phase1 import agents_v2

        return agents_v2.engineering(state)
    chunks = state.get("eng_chunks", [])[:6]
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
    previous = state.get("unsupported_claims", [])
    response = chat(
        [
            {
                "role": "system",
                "content": (
                    "Answer only from the supplied local document chunks. Return JSON with not_found, "
                    "bullets (each has text and a chunks array of supporting ids), exam_tips, and key_terms. "
                    "Every factual bullet must cite one or more supplied chunk ids. Do not use model memory. "
                    "For a normal concept question, give a direct definition and about four concise factual bullets "
                    "when the retrieved notes support them. Do not stop after one bullet if more are supported. "
                    "Use fewer points when the notes provide less evidence; never add filler or outside facts. "
                    "If the context is insufficient, set not_found=true and return no bullets. "
                    "Do not repeat these claims, which failed support review: "
                    + json.dumps(previous, ensure_ascii=False)
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": state["query"], "rewritten_query": state["plan"]["rewritten_query"], "chunks": context},
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0.2,
        json_mode=True,
    )
    draft = _as_dict(response)
    valid_ids = {chunk["id"] for chunk in chunks}
    bullets: list[dict[str, Any]] = []
    raw_bullets = draft.get("bullets", [])
    if isinstance(raw_bullets, list):
        for item in raw_bullets:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            refs = item.get("chunks", [])
            refs = [ref for ref in refs if ref in valid_ids] if isinstance(refs, list) else []
            if refs and item["text"].strip():
                bullets.append({"text": item["text"].strip(), "chunks": refs})
    return {
        "eng_draft": {
            "not_found": bool(draft.get("not_found")) or not bullets,
            "bullets": bullets,
            "exam_tips": [x for x in draft.get("exam_tips", []) if isinstance(x, str)][:3]
            if isinstance(draft.get("exam_tips", []), list) else [],
            "key_terms": [x for x in draft.get("key_terms", []) if isinstance(x, str)][:8]
            if isinstance(draft.get("key_terms", []), list) else [],
        }
    }


INDUSTRY_EXTRA_LABEL = (
    "Extra explanation (AI general knowledge, not from your notes or curated sources). "
    "It may contain mistakes; check your textbook."
)
_UNSAFE_EXTRA = re.compile(
    r"\b(?:google|microsoft|amazon|aws|azure|meta|facebook|apple|netflix|cisco|"
    r"ibm|oracle|nvidia|openai|anthropic|infosys|wipro|tcs|accenture|adobe|"
    r"salesforce|kubernetes|terraform|cloudflare)\b|https?://|\d|[%$₹]",
    re.I,
)


def industry_extra(query: str, topic: str) -> dict[str, Any]:
    """Generate a separate, explicitly requested general-knowledge industry extra."""
    if INDUSTRY_FALLBACK != "opt_in":
        return {"available": False, "label": INDUSTRY_EXTRA_LABEL, "bullets": []}
    response = chat(
        [
            {
                "role": "system",
                "content": (
                    "Write a short optional industry explanation from general knowledge. "
                    "Return JSON with a bullets array containing at most five short strings. "
                    "Use broad, stable practices only. Do not include statistics, dates, percentages, "
                    "numbers, company names, vendor names, product names, URLs, or claims about a named "
                    "company. Do not claim this is verified or from the user's notes. If you cannot follow "
                    "these rules, return {\"bullets\": []}."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({"topic": topic, "question": query}, ensure_ascii=False),
            },
        ],
        temperature=0.2,
        json_mode=True,
        num_predict=400,
    )
    result = _as_dict(response)
    raw_bullets = result.get("bullets", [])
    bullets = [
        value.strip()[:420]
        for value in raw_bullets
        if isinstance(value, str)
        and value.strip()
        and not _UNSAFE_EXTRA.search(value)
    ][:5] if isinstance(raw_bullets, list) else []
    return {
        "available": bool(bullets),
        "mode": "opt_in_ai_extra",
        "label": INDUSTRY_EXTRA_LABEL,
        "bullets": bullets,
    }


def _clean_industry_text(value: str) -> str:
    value = re.sub(r"(?m)^\s*#{1,6}\s+.*$", " ", value)
    value = re.sub(r"^\[[^\]]*\|\s*What it is in industry[^\]]*\]\s*", "", value, flags=re.I)
    value = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", value)
    value = re.sub(r"\[\[\s*\d+\s*\]\]", "", value)
    value = re.sub(r"(?im)^\s*[-*•]\s*", "", value)
    value = re.sub(r"\s+", " ", value)
    return re.sub(r"[*_`]+", "", value).strip()


def _industry_note_sentences(chunks: list[dict[str, Any]]) -> tuple[list[dict[str, str]], dict[str, dict[str, Any]]]:
    candidates: list[dict[str, str]] = []
    by_id: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for index, chunk in enumerate(chunks, start=1):
        chunk_id = f"t{index}"
        by_id[chunk_id] = chunk
        raw = re.sub(r"(?im)^\s*##\s+Sources(?:\s+\(URLs\))?\s*$[\s\S]*", "", str(chunk.get("document", "")))
        abbreviation_mark = "\ue000"
        raw = re.sub(r"\b(e\.g|i\.e|etc|vs)\.", rf"\1{abbreviation_mark}", raw, flags=re.I)
        for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|[\r\n]+", raw):
            sentence = _clean_industry_text(part).replace(abbreviation_mark, ".")
            if not 28 <= len(sentence) <= 500 or re.search(r"https?://|\bsource\s*:", sentence, re.I):
                continue
            normalized = re.sub(r"\W+", " ", sentence.casefold()).strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            candidates.append({"text": sentence, "cites": chunk_id})
    return candidates, by_id


def trend(state: dict[str, Any]) -> dict[str, Any]:
    plan = state["plan"]
    trend_query = f"{plan.get('topic', '')} {plan.get('rewritten_query', '')}".strip()
    try:
        chunks = retrieve_trend(trend_query, subject=plan.get("subject"), k=5)
        if not chunks and plan.get("subject"):
            chunks = retrieve_trend(trend_query, k=5)
    except LocalModelError:
        chunks = []
    chunks = [chunk for chunk in chunks if float(chunk.get("distance", 1.0)) <= 0.65]
    if not chunks:
        return {
            "trend_chunks": [],
            "trend_draft": {
                "available": False,
                "mode": "local_notes",
                "summary": "Not stated in the provided sources.",
                "bullets": [],
                "label": "Not stated in the provided sources.",
            },
        }

    candidates, chunk_by_id = _industry_note_sentences(chunks)
    if not candidates:
        return {
            "trend_chunks": chunks,
            "trend_draft": {
                "available": False,
                "mode": "local_notes",
                "summary": "Not stated in the provided sources.",
                "bullets": [],
                "label": "Not stated in the provided sources.",
            },
        }

    context = [
        {"id": f"t{index}", "text": str(chunk.get("document", ""))[:2200]}
        for index, chunk in enumerate(chunks, start=1)
    ]
    try:
        response = chat(
            [
                {
                    "role": "system",
                    "content": (
                        "You format retrieved curated industry notes as clear bullet points. Use ONLY the supplied note chunks. "
                        "Select up to eight distinct complete sentences that directly relate to the question. Copy each selected "
                        "sentence exactly from one cited chunk; do not paraphrase, add facts, citations, URLs, or source headings. "
                        "Return JSON only: {bullets:[{text:string,cites:[chunk_id]}]}. Each bullet must cite its exact chunk id."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps({"question": state.get("query"), "chunks": context}, ensure_ascii=False),
                },
            ],
            temperature=0.1,
            json_mode=True,
            num_predict=700,
        )
    except LocalModelError:
        response = {}

    candidate_index = {
        (item["cites"], re.sub(r"\W+", " ", item["text"].casefold()).strip()): item
        for item in candidates
    }
    selected: list[dict[str, str]] = []
    selected_texts: set[str] = set()
    if isinstance(response, dict) and isinstance(response.get("bullets"), list):
        for item in response["bullets"]:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            cites = item.get("cites")
            if not isinstance(cites, list):
                continue
            text = _clean_industry_text(item["text"])
            normalized = re.sub(r"\W+", " ", text.casefold()).strip()
            source_id = next(
                (cite for cite in cites if isinstance(cite, str) and (cite, normalized) in candidate_index),
                None,
            )
            if source_id is None or normalized in selected_texts:
                continue
            selected.append(candidate_index[(source_id, normalized)])
            selected_texts.add(normalized)
            if len(selected) >= 8:
                break
    if not selected:
        selected = candidates[:8]

    bullet_items = [
        {
            "text": item["text"],
            "source": str(chunk_by_id[item["cites"]]["metadata"].get("file") or "Curated industry notes"),
        }
        for item in selected
    ]
    summary = "\n".join(item["text"] for item in bullet_items)
    source_files = sorted(
        {
            str(chunk["metadata"].get("file"))
            for chunk in chunks
            if chunk["metadata"].get("file")
        }
    )
    metadata = [chunk["metadata"] for chunk in chunks]
    topic = next((str(item.get("topic")) for item in metadata if item.get("topic")), plan.get("topic", "industry"))
    source_urls: set[str] = set()
    trend_root = (PROJECT_ROOT / "Data" / "trend").resolve()
    for source_file in source_files:
        source_path = (trend_root / source_file).resolve()
        if trend_root not in source_path.parents or not source_path.is_file():
            continue
        try:
            source_text = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        source_section = re.search(
            r"(?ims)^##\s+Sources(?:\s+\(URLs\))?\s*$([\s\S]*?)(?=^##\s+|\Z)",
            source_text,
        )
        if source_section:
            source_urls.update(
                value.rstrip(".,);]")
                for value in re.findall(r"https?://[^\s<>]+", source_section.group(1))
            )
    reviewed = sorted({str(item["last_reviewed"]) for item in metadata if item.get("last_reviewed")})
    return {
        "trend_chunks": chunks,
        "trend_draft": {
            "available": True,
            "mode": "local_notes",
            "summary": summary,
            "bullets": bullet_items,
            "sources": source_files,
            "source_urls": sorted(source_urls),
            "last_reviewed": reviewed[-1] if reviewed else None,
            "label": f"Curated note: {topic} in industry",
        },
    }


def pedagogy(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("answer_v2"):
        from app.phase1 import agents_v2

        return agents_v2.pedagogy(state)
    draft = state.get("eng_draft", {})
    chunk_by_id = {chunk["id"]: chunk for chunk in state.get("eng_chunks", [])}
    bullets: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, int | None]] = set()
    for bullet in draft.get("bullets", []):
        citations = []
        for chunk_id in bullet.get("chunks", []):
            chunk = chunk_by_id.get(chunk_id)
            if not chunk:
                continue
            metadata = chunk["metadata"]
            citations.append(
                f"{metadata.get('subject', 'Study notes')}, page {metadata.get('page', '?')}"
            )
            identity = (str(metadata.get("file", "")), metadata.get("page"))
            if identity not in seen_sources:
                seen_sources.add(identity)
                sources.append(
                    {
                        "subject": metadata.get("subject"),
                        "code": metadata.get("code"),
                        "semester": metadata.get("semester"),
                        "module": metadata.get("module"),
                        "page": metadata.get("page"),
                        "file": metadata.get("file"),
                    }
                )
        if citations:
            bullets.append({"text": bullet["text"], "citations": sorted(set(citations))})
    industry = state.get("trend_draft", {"available": False})
    final = {
        "message": None,
        "concept": {
            "title": state.get("plan", {}).get("topic", state.get("query", "")),
            "bullets": bullets,
            "exam_tip": (draft.get("exam_tips") or [""])[0],
            "key_terms": draft.get("key_terms", []),
        },
        "industry": industry,
        "sources": sources,
        "confidence": "medium",
        "validation": {"passed": False, "removed_claims": 0, "claims": []},
    }
    if draft.get("not_found") or not bullets:
        final["message"] = "Not found in your notes. Try naming a subject or course topic from your library."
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
    return {"formatted": final}


def validation(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("answer_v2"):
        from app.phase1 import agents_v2

        return agents_v2.validation(state)
    final = state.get("formatted", {})
    answer_style = state.get("answer_style") or final.get("answer_style") or "strict"
    bullets = final.get("concept", {}).get("bullets", [])
    if not bullets:
        return {
            "validation": {"passed": True, "claims": [], "unsupported_ids": [], "has_general_knowledge": False},
            "formatted": final,
            "final": final,
        }

    chunk_map = {chunk["id"]: chunk for chunk in state.get("eng_chunks", [])}
    draft_bullets = state.get("eng_draft", {}).get("bullets", [])
    claims = []
    verdict_by_id: dict[int, str] = {}
    for index, bullet in enumerate(bullets, start=1):
        citations = bullet.get("citations", [])
        source = bullet.get("source", "notes" if citations else "general")
        if answer_style == "enriched" and (source == "general" or not citations):
            verdict_by_id[index] = "supported"
            continue
        supporting = []
        draft_bullet = draft_bullets[index - 1] if index <= len(draft_bullets) else {}
        for chunk_id in draft_bullet.get("chunks", []):
            chunk = chunk_map.get(chunk_id)
            if chunk:
                meta = chunk["metadata"]
                supporting.append(
                    {"file": meta.get("file"), "page": meta.get("page"), "text": chunk["document"]}
                )
        claims.append({"id": index, "claim": bullet["text"], "citations": citations, "context": supporting[:8]})
    if claims:
        checked = chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Check whether each claim is supported by its supplied cited excerpts. Return JSON: "
                        "{claims:[{id: integer, verdict: supported|partial|unsupported}]}. Do not use outside knowledge. "
                        "Judge meaning rather than exact wording and return one verdict for every claim id. "
                        "Only use supported when the context directly entails the claim."
                    ),
                },
                {"role": "user", "content": json.dumps({"claims": claims}, ensure_ascii=False)},
            ],
            temperature=0,
            json_mode=True,
        )
        result = _as_dict(checked)
        for item in result.get("claims", []) if isinstance(result.get("claims"), list) else []:
            if isinstance(item, dict) and item.get("verdict") in {"supported", "partial", "unsupported"}:
                verdict_by_id[item.get("id")] = item.get("verdict")
    unsupported = [
        index
        for index in range(1, len(bullets) + 1)
        if verdict_by_id.get(index) in {"partial", "unsupported"}
    ]
    unverified = [
        index
        for index in range(1, len(bullets) + 1)
        if index not in verdict_by_id
    ]
    has_general_knowledge = any(
        bullet.get("source") == "general" or not bullet.get("citations")
        for bullet in bullets
    )
    validation_result = {
        "passed": not unsupported and not unverified,
        "claims": [
            {"id": index, "verdict": verdict_by_id.get(index, "unverified")}
            for index in range(1, len(bullets) + 1)
        ],
        "unsupported_ids": unsupported,
        "unverified_ids": unverified,
        "has_general_knowledge": has_general_knowledge,
    }
    retries = int(state.get("retries", 0))
    updated = dict(final)
    updated["has_general_knowledge"] = has_general_knowledge
    updated["answer_style"] = answer_style
    if unsupported and retries >= 2:
        updated["concept"]["bullets"] = [bullet for index, bullet in enumerate(bullets, start=1) if index not in unsupported]
        updated["validation"] = {
            **validation_result,
            "removed_claims": len(unsupported),
            "passed": False,
        }
        updated["confidence"] = "low"
        updated["message"] = "Some claims were removed because the cited notes did not support them."
    else:
        updated["validation"] = {**validation_result, "removed_claims": 0}
        best_distance = float(state.get("best_distance", 1.0))
        chunk_count = len(state.get("eng_chunks", []))
        if chunk_count < 3:
            updated["confidence"] = "low"
        elif not unsupported and not unverified and best_distance < 0.35:
            updated["confidence"] = "high"
        else:
            updated["confidence"] = "medium"
        if unverified:
            updated["message"] = "Some claims could not be fully verified against the cited notes."
    return {"validation": validation_result, "unsupported_claims": [claims[i - 1]["claim"] for i in unsupported], "formatted": updated, "final": updated}


def prepare_retry(state: dict[str, Any]) -> dict[str, Any]:
    return {"retries": int(state.get("retries", 0)) + 1}
