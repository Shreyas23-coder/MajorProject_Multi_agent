"""Chunk converted engineering Markdown and store it in the shared SQLite DB.

Before running, fill Data/manifest.yaml with one entry for each converted
Markdown file. This script refuses empty or incomplete manifests.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.db import init_db
from app.llm import LocalModelError, embed
from app.phase1.vector_store import replace_source_chunks

MARKDOWN_DIR = PROJECT_ROOT / "Data" / "Markdown"
MANIFEST_PATH = PROJECT_ROOT / "Data" / "manifest.yaml"

BATCH_SIZE = 32
MIN_CHUNK_CHARS = 80
PAGE_MARKER = re.compile(r"<!--\s*page:(\d+)\s*-->")
MODULE_MARKER = re.compile(r"(?im)^\s*(?:module|unit)\s*[-:#]?\s*([1-5])\b")


def modules_in(text: str) -> list[int]:
    """Read explicit module/unit headings without interpreting arbitrary prose."""
    plain = re.sub(r"<[^>]*>", " ", text)
    plain = re.sub(r"[`*_#]+", "", plain)
    return [int(match.group(1)) for match in MODULE_MARKER.finditer(plain)]


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def validate_manifest(entries: Any) -> list[dict[str, Any]]:
    """Check manifest shape and referenced Markdown files before ingestion."""
    if not isinstance(entries, list) or not entries:
        raise ValueError(
            f"{MANIFEST_PATH} is empty. Add one YAML entry per converted file in "
            "Data/Markdown before ingesting."
        )

    required = ("file", "subject", "code", "semester", "module", "type")
    allowed_types = {"notes", "textbook", "syllabus"}
    seen_files: set[str] = set()
    validated: list[dict[str, Any]] = []

    markdown_root = MARKDOWN_DIR.resolve()
    for index, raw in enumerate(entries, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Manifest entry {index} must be a YAML mapping.")

        missing = [key for key in required if key not in raw or raw[key] in (None, "")]
        if missing:
            raise ValueError(f"Manifest entry {index} is missing: {', '.join(missing)}.")

        if any(str(raw[key]).strip().upper() == "TODO" for key in required):
            raise ValueError(
                f"Manifest entry {index} still contains TODO. Fill its metadata first."
            )

        file_name = str(raw["file"])
        if not file_name.lower().endswith(".md"):
            raise ValueError(f"Manifest entry {index} file must end in .md: {file_name}")

        source = (MARKDOWN_DIR / file_name).resolve()
        try:
            source.relative_to(markdown_root)
        except ValueError:
            raise ValueError(f"Manifest file escapes Data/Markdown: {file_name}") from None

        if not source.is_file():
            raise ValueError(f"Manifest entry {index} file does not exist: {source}")

        normalized_name = str(source).casefold()
        if normalized_name in seen_files:
            raise ValueError(f"Manifest lists the same file more than once: {file_name}")
        seen_files.add(normalized_name)

        doc_type = str(raw["type"]).strip().lower()
        if doc_type not in allowed_types:
            raise ValueError(
                f"Manifest entry {index} has type {doc_type!r}; "
                "use notes, textbook, or syllabus."
            )

        for number_key in ("semester", "module"):
            if not isinstance(raw[number_key], int):
                raise ValueError(
                    f"Manifest entry {index} {number_key} must be an integer "
                    "(use 0 when the file covers the whole subject)."
                )

        validated.append(
            {
                **raw,
                "file": file_name,
                "subject": str(raw["subject"]).strip(),
                "code": str(raw["code"]).strip(),
                "type": doc_type,
            }
        )

    return validated


def page_sections(text: str, file_name: str) -> list[tuple[int, str]]:
    """Read page-number markers emitted by scripts/01_convert.py."""
    pieces = PAGE_MARKER.split(text)
    if len(pieces) < 3:
        raise ValueError(
            f"{file_name} has no page markers. Recreate it with scripts/01_convert.py."
        )

    return [
        (int(pieces[index]), pieces[index + 1])
        for index in range(1, len(pieces), 2)
    ]


def main() -> int:
    if not MANIFEST_PATH.is_file():
        return fail(f"Manifest file not found: {MANIFEST_PATH}")
    if not MARKDOWN_DIR.is_dir():
        return fail(f"Converted Markdown folder not found: {MARKDOWN_DIR}")

    try:
        import yaml
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError as exc:
        return fail(
            f"Missing approved project dependency: {exc.name}. "
            "Set up the hash-locked project environment first."
        )

    try:
        raw_entries = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
        entries = validate_manifest(raw_entries)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        return fail(f"Cannot use manifest: {exc}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=2400,
        chunk_overlap=300,
    )
    init_db()

    for entry in entries:
        file_name = entry["file"]
        source_path = MARKDOWN_DIR / file_name
        text = source_path.read_text(encoding="utf-8")
        try:
            pages = page_sections(text, file_name)
        except ValueError as exc:
            return fail(str(exc))

        collection_name = (
            "vtu_syllabus" if entry["type"] == "syllabus" else "vtu_notes"
        )
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []
        ids: list[str] = []
        current_module = int(entry["module"])

        for page_number, body in pages:
            headings = re.findall(r"^#{1,4}\s+(.+)$", body, flags=re.MULTILINE)
            heading = headings[-1].strip() if headings else ""
            for chunk_number, piece in enumerate(splitter.split_text(body)):
                if len(piece.strip()) < MIN_CHUNK_CHARS:
                    continue

                if entry["type"] == "syllabus" and re.search(r"\bCourse\s+Code\b", piece, re.IGNORECASE):
                    current_module = int(entry["module"])
                detected_modules = modules_in(piece)
                if entry["module"]:
                    chunk_module = int(entry["module"])
                elif entry["type"] == "textbook":
                    chunk_module = 0
                elif detected_modules:
                    unique_modules = set(detected_modules)
                    chunk_module = detected_modules[-1] if len(unique_modules) == 1 else 0
                    current_module = detected_modules[-1]
                else:
                    chunk_module = current_module

                label = f"[{entry['subject']} | {heading}]\n"
                documents.append(label + piece)
                metadatas.append(
                    {
                        "subject": entry["subject"],
                        "code": entry["code"],
                        "semester": entry["semester"],
                        "module": chunk_module,
                        "type": entry["type"],
                        "file": file_name,
                        "page": page_number,
                        "heading": heading,
                    }
                )
                ids.append(f"{file_name}::p{page_number}::c{chunk_number}")

        if not documents:
            print(f"SKIP {file_name}: no usable chunks were produced", file=sys.stderr)
            continue

        # Embed the whole source first. The DB replacement happens only after
        # every batch succeeds, so a failed Ollama call cannot delete old rows.
        prepared_chunks: list[dict[str, Any]] = []

        for start in range(0, len(documents), BATCH_SIZE):
            end = start + BATCH_SIZE
            batch_documents = documents[start:end]
            try:
                embeddings = embed(batch_documents)
            except LocalModelError as exc:
                return fail(f"Cannot embed {file_name}: {exc}")

            prepared_chunks.extend(
                {
                    "id": chunk_id,
                    "document": document,
                    "embedding": embedding,
                    "metadata": metadata,
                }
                for chunk_id, document, embedding, metadata in zip(
                    ids[start:end],
                    batch_documents,
                    embeddings,
                    metadatas[start:end],
                    strict=True,
                )
            )

        stored = replace_source_chunks(collection_name, file_name, prepared_chunks)
        print(f"OK  {file_name}: {stored} chunks -> app.db/{collection_name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
