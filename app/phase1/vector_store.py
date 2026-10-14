"""SQLite-backed storage and cosine search for Phase 1 document chunks."""

from __future__ import annotations

import json
import math
import re
import struct
from collections.abc import Mapping, Sequence
from typing import Any

from app.db import connect_db, init_db

COLLECTIONS = {"vtu_notes", "vtu_syllabus", "industry_trends"}


def _normalized_vector(values: Sequence[float]) -> tuple[float, ...]:
    """Validate and normalize one embedding so cosine search is a dot product."""
    try:
        vector = tuple(float(value) for value in values)
    except (TypeError, ValueError) as exc:
        raise ValueError("Embedding values must be numbers.") from exc

    if not vector:
        raise ValueError("Embedding must contain at least one value.")
    if not all(math.isfinite(value) for value in vector):
        raise ValueError("Embedding values must be finite numbers.")

    norm = math.sqrt(math.fsum(value * value for value in vector))
    if norm == 0:
        raise ValueError("Embedding must not be a zero vector.")
    return tuple(value / norm for value in vector)


def replace_source_chunks(
    collection: str,
    source_file: str,
    chunks: Sequence[Mapping[str, Any]],
) -> int:
    """Atomically replace one source file's rows after its embeddings are ready."""
    if collection not in COLLECTIONS:
        raise ValueError(f"Unknown document collection: {collection}")
    if not source_file:
        raise ValueError("A source file name is required.")
    if not chunks:
        raise ValueError("Refusing to replace a source with zero chunks.")

    prepared: list[tuple[str, str, str, bytes, int, str]] = []
    dimensions: set[int] = set()
    for chunk in chunks:
        chunk_id = str(chunk.get("id", "")).strip()
        document = str(chunk.get("document", ""))
        metadata = chunk.get("metadata")
        if not chunk_id or not document.strip() or not isinstance(metadata, Mapping):
            raise ValueError("Each chunk needs a non-empty id, document, and metadata mapping.")

        vector = _normalized_vector(chunk.get("embedding", ()))
        dimensions.add(len(vector))
        packed = struct.pack(f"<{len(vector)}f", *vector)
        metadata_json = json.dumps(
            dict(metadata), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        prepared.append(
            (chunk_id, document, source_file, packed, len(vector), metadata_json)
        )

    if len(dimensions) != 1:
        raise ValueError("All embeddings for one source file must have the same dimension.")
    new_dimension = next(iter(dimensions))

    init_db()
    connection = connect_db()
    try:
        with connection:
            existing = connection.execute(
                """
                SELECT DISTINCT embedding_dimension
                FROM document_chunks
                WHERE collection = ? AND source_file <> ?
                """,
                (collection, source_file),
            ).fetchall()
            if any(row[0] != new_dimension for row in existing):
                raise ValueError(
                    "This collection already uses a different embedding dimension. "
                    "Re-ingest all source files in the collection with the same model."
                )

            connection.execute(
                "DELETE FROM document_chunks WHERE collection = ? AND source_file = ?",
                (collection, source_file),
            )
            connection.executemany(
                """
                INSERT INTO document_chunks (
                    collection, chunk_id, source_file, document,
                    embedding, embedding_dimension, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (collection, chunk_id, file_name, document, embedding, dimension, metadata)
                    for chunk_id, document, file_name, embedding, dimension, metadata in prepared
                ],
            )
        return len(prepared)
    finally:
        connection.close()


def collection_count(collection: str) -> int:
    """Return the number of stored chunks in a logical collection."""
    if collection not in COLLECTIONS:
        raise ValueError(f"Unknown document collection: {collection}")

    connection = connect_db()
    try:
        row = connection.execute(
            "SELECT COUNT(*) FROM document_chunks WHERE collection = ?", (collection,)
        ).fetchone()
        return int(row[0])
    finally:
        connection.close()


def _matches(metadata: Mapping[str, Any], where: Mapping[str, Any] | None) -> bool:
    """Apply exact metadata filters, with membership checks for list values."""
    if not where:
        return True

    for key, expected in where.items():
        actual = metadata.get(key)
        if isinstance(actual, list):
            if expected not in actual:
                return False
        elif isinstance(expected, list):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


def query_chunks(
    collection: str,
    embedding: Sequence[float],
    *,
    k: int,
    where: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return the nearest chunks by cosine distance after metadata filtering."""
    if collection not in COLLECTIONS:
        raise ValueError(f"Unknown document collection: {collection}")
    if k < 1:
        return []

    query = _normalized_vector(embedding)
    connection = connect_db()
    try:
        rows = connection.execute(
            """
            SELECT chunk_id, document, embedding, embedding_dimension, metadata_json
            FROM document_chunks
            WHERE collection = ?
            """,
            (collection,),
        ).fetchall()
    finally:
        connection.close()

    ranked: list[dict[str, Any]] = []
    for row in rows:
        if row[3] != len(query):
            raise ValueError(
                "Query embedding dimension does not match the stored collection. "
                "Confirm EMBED_MODEL and re-ingest the source files if it changed."
            )

        metadata = json.loads(row[4])
        if not _matches(metadata, where):
            continue

        expected_bytes = row[3] * 4
        if len(row[2]) != expected_bytes:
            raise ValueError(f"Stored embedding for chunk {row[0]!r} has an invalid size.")
        candidate = struct.unpack(f"<{row[3]}f", row[2])
        similarity = math.fsum(a * b for a, b in zip(query, candidate, strict=True))
        similarity = max(-1.0, min(1.0, similarity))
        ranked.append(
            {
                "id": row[0],
                "document": row[1],
                "metadata": metadata,
                "distance": 1.0 - similarity,
            }
        )

    ranked.sort(key=lambda result: (result["distance"], result["id"]))
    return ranked[:k]


_NOTE_CHUNK_ORDER = re.compile(r"::p(\d+)::c(\d+)$")


def adjacent_chunks(
    collection: str,
    anchors: Sequence[Mapping[str, Any]],
    *,
    radius: int = 1,
) -> list[dict[str, Any]]:
    """Read the previous and next stored chunks around each hit in the same file.

    This helper is deliberately read-only. It never initializes or mutates the
    database, which makes it safe for retrieval tracing and evaluation.
    """
    if collection not in COLLECTIONS:
        raise ValueError(f"Unknown document collection: {collection}")
    if radius < 1 or not anchors:
        return []

    anchor_ids = {str(anchor.get("id", "")) for anchor in anchors}
    files = {
        str(anchor.get("metadata", {}).get("file", ""))
        for anchor in anchors
        if anchor.get("metadata", {}).get("file")
    }
    if not files:
        return []

    placeholders = ", ".join("?" for _ in files)
    connection = connect_db()
    try:
        rows = connection.execute(
            f"""
            SELECT chunk_id, document, metadata_json
            FROM document_chunks
            WHERE collection = ? AND source_file IN ({placeholders})
            """,
            (collection, *sorted(files)),
        ).fetchall()
    finally:
        connection.close()

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        metadata = json.loads(row[2])
        chunk_id = str(row[0])
        file_name = str(metadata.get("file") or "")
        order = _NOTE_CHUNK_ORDER.search(chunk_id)
        if not file_name or not order:
            continue
        grouped.setdefault(file_name, []).append(
            {
                "id": chunk_id,
                "document": row[1],
                "metadata": metadata,
                "page_order": int(order.group(1)),
                "chunk_order": int(order.group(2)),
            }
        )

    neighbors: dict[str, dict[str, Any]] = {}
    for file_chunks in grouped.values():
        file_chunks.sort(key=lambda chunk: (chunk["page_order"], chunk["chunk_order"]))
        positions = {chunk["id"]: index for index, chunk in enumerate(file_chunks)}
        for anchor in anchors:
            anchor_id = str(anchor.get("id", ""))
            position = positions.get(anchor_id)
            if position is None:
                continue
            anchor_page = file_chunks[position]["page_order"]
            for offset in range(-radius, radius + 1):
                if offset == 0:
                    continue
                neighbor_position = position + offset
                if not 0 <= neighbor_position < len(file_chunks):
                    continue
                neighbor = file_chunks[neighbor_position]
                if abs(neighbor["page_order"] - anchor_page) > 1 or neighbor["id"] in anchor_ids:
                    continue
                result = {key: value for key, value in neighbor.items() if not key.endswith("_order")}
                result["distance"] = float(anchor.get("distance", 1.0))
                result["adjacent"] = True
                result["anchor_id"] = anchor_id
                current = neighbors.get(result["id"])
                if current is None or result["distance"] < current["distance"]:
                    neighbors[result["id"]] = result

    return sorted(neighbors.values(), key=lambda item: (item["distance"], item["id"]))
