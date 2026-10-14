"""Local SQLite retrieval helpers for Phase 1."""

from __future__ import annotations

from typing import Any

from app.config import EMBED_MODEL
from app.llm import embed
from app.phase1.vector_store import collection_count, query_chunks


def _embed_query(query: str) -> list[float]:
    embeddings = embed([query])
    if not embeddings or not embeddings[0]:
        raise RuntimeError(
            f"Ollama returned no query embedding. Confirm {EMBED_MODEL!r} is available."
        )
    return embeddings[0]


def _query_collection(
    collection_name: str,
    query: str,
    *,
    k: int,
    where: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if collection_count(collection_name) == 0:
        return []

    return query_chunks(
        collection_name,
        _embed_query(query),
        k=k,
        where=where,
    )


def retrieve_notes(
    query: str,
    *,
    subject: str | None = None,
    module: int | None = None,
    k: int = 8,
) -> list[dict[str, Any]]:
    """Retrieve note chunks, relaxing metadata filters when too few match."""
    filters: dict[str, Any] = {}
    if subject:
        filters["subject"] = subject
    if module is not None:
        filters["module"] = module

    results = _query_collection(
        "vtu_notes",
        query,
        k=k,
        where=filters or None,
    )
    if len(results) >= 3 or not filters:
        return results

    if module is not None and subject:
        results = _query_collection(
            "vtu_notes",
            query,
            k=k,
            where={"subject": subject},
        )
        if len(results) >= 3:
            return results

    return _query_collection("vtu_notes", query, k=k)


def retrieve_syllabus(
    query: str,
    *,
    k: int = 2,
    course_code: str | None = None,
) -> list[dict[str, Any]]:
    """Retrieve syllabus chunks, preferring the selected course code when known."""
    if course_code:
        candidates = _query_collection("vtu_syllabus", query, k=100)
        code = course_code.casefold()
        matched = [
            chunk
            for chunk in candidates
            if code in str(chunk["metadata"].get("code", "")).casefold()
        ]
        if matched:
            return matched[:k]
    return _query_collection("vtu_syllabus", query, k=k)


def retrieve_trend(
    query: str,
    *,
    topic: str | None = None,
    subject: str | None = None,
    k: int = 3,
) -> list[dict[str, Any]]:
    """Retrieve local industry-note chunks, optionally filtered by topic/subject."""
    filters: dict[str, Any] = {}
    if topic:
        filters["topic"] = topic
    if subject:
        filters["subjects"] = subject
    return _query_collection("industry_trends", query, k=k, where=filters or None)
