"""Ingest curated industry Markdown into the shared SQLite document table.

The source files under Data/trend are read-only inputs. The importer accepts
YAML front matter or the simple key/value headers already used by the corpus.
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

TREND_DIR = PROJECT_ROOT / "Data" / "trend"

COLLECTION_NAME = "industry_trends"
BATCH_SIZE = 32
METADATA_FIELDS = ("topic", "subjects", "modules", "tags", "last_reviewed", "title", "name")
SECTION_HEADINGS = {
    "what it is in industry",
    "how it works in a real system",
    "real-world examples",
    "real world examples",
    "tools and technologies",
    "case study",
    "common problems in practice",
    "career roles that use this",
    "project idea for students",
    "sources",
}


def split_front_matter(text: str, path: Path, yaml: Any) -> tuple[dict[str, Any], str]:
    """Read delimited YAML or a leading set of known key/value fields."""
    lines = text.lstrip("\ufeff").splitlines()

    if lines and lines[0].strip() == "---":
        closing = next(
            (index for index in range(1, len(lines)) if lines[index].strip() == "---"),
            None,
        )
        if closing is not None:
            metadata = yaml.safe_load("\n".join(lines[1:closing])) or {}
            body = "\n".join(lines[closing + 1 :]).lstrip()
            if not isinstance(metadata, dict):
                raise ValueError(f"{path}: metadata must be a YAML mapping.")
            return metadata, body

        # Some existing files have an opening `---` and a longer dashed
        # separator after their header. Treat that as loose metadata below.
        lines = lines[1:]

    header: list[str] = []
    cursor = 0
    started = False
    while cursor < len(lines):
        line = lines[cursor].strip()
        if not line:
            if started:
                cursor += 1
                break
            cursor += 1
            continue
        if started and re.fullmatch(r"-{3,}", line):
            cursor += 1
            break
        if started and (
            line.startswith("#") or line.rstrip(":").lower() in SECTION_HEADINGS
        ):
            break

        key_match = re.match(
            r"^(?:name\s*=\s*|(?:topic|subjects|modules|tags|last_reviewed|title)\s*:)",
            line,
            flags=re.IGNORECASE,
        )
        if key_match:
            started = True
        if started:
            header.append(line)
            cursor += 1
        else:
            break

    metadata: dict[str, Any] = {}
    header_text = "\n".join(header)
    field_pattern = re.compile(
        r"(?<![A-Za-z0-9_-])(?P<key>topic|subjects|modules|tags|last_reviewed|title|name)"
        r"\s*(?::|=)\s*",
        flags=re.IGNORECASE,
    )
    matches = list(field_pattern.finditer(header_text))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(header_text)
        value = header_text[match.end() : end].strip()
        value = value.replace(r"\[", "[").replace(r"\]", "]").strip()
        try:
            parsed = yaml.safe_load(value) if value else None
        except yaml.YAMLError:
            parsed = value
        if parsed not in (None, "---"):
            metadata[match.group("key").lower()] = parsed

    body = "\n".join(lines[cursor:]).lstrip()

    if not isinstance(metadata, dict):
        raise ValueError(f"{path}: metadata must be a YAML mapping.")
    while body.splitlines() and body.splitlines()[0].strip() == "---":
        body = "\n".join(body.splitlines()[1:]).lstrip()
    return metadata, body


def split_sections(body: str) -> list[tuple[str, str]]:
    """Split Markdown headings, including common unmarked corpus headings."""
    heading_pattern = re.compile(
        r"^(?:#{2,6}\s+|\*\*)?(?P<title>.+?)(?:\*\*)?\s*:?[ \t]*$",
        flags=re.MULTILINE,
    )
    matches = [
        match
        for match in heading_pattern.finditer(body)
        if match.group("title").strip().lower() in SECTION_HEADINGS
        or body[match.start() : match.end()].lstrip().startswith("##")
    ]
    if not matches:
        return [("Overview", body.strip())] if body.strip() else []

    sections: list[tuple[str, str]] = []
    preamble = body[: matches[0].start()].strip()
    if preamble:
        sections.append(("Overview", preamble))

    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        content = body[start:end].strip()
        if content:
            sections.append((match.group("title").strip(), content))

    return sections


def json_safe(value: Any) -> Any:
    """Keep YAML metadata JSON-compatible while preserving list values for filters."""
    if value is None:
        return None
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def main() -> int:
    if not TREND_DIR.is_dir():
        print(f"Trend source folder was not found: {TREND_DIR}", file=sys.stderr)
        return 1

    markdown_files = sorted(TREND_DIR.rglob("*.md"), key=lambda path: str(path).casefold())
    if not markdown_files:
        print(f"No Markdown files found under {TREND_DIR}", file=sys.stderr)
        return 1

    try:
        import yaml
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError as exc:
        print(
            f"Missing approved project dependency: {exc.name}. "
            "Set up the hash-locked project environment first.",
            file=sys.stderr,
        )
        return 2

    splitter = RecursiveCharacterTextSplitter(chunk_size=2400, chunk_overlap=300)
    prepared: list[tuple[str, list[str], list[dict[str, Any]], list[str]]] = []

    # Parse every source before changing the database, so malformed files do
    # not leave a half-ingested collection.
    for source_path in markdown_files:
        relative_file = source_path.relative_to(TREND_DIR).as_posix()
        try:
            text = source_path.read_text(encoding="utf-8-sig")
            front, body = split_front_matter(text, source_path, yaml)
            topic_value = front.get("topic") or front.get("title") or front.get("name")
            topic = str(
                topic_value or source_path.stem.replace("_", " ").replace("-", " ")
            ).strip()
            sections = split_sections(body)

            documents: list[str] = []
            metadatas: list[dict[str, Any]] = []
            ids: list[str] = []
            for section_index, (section, content) in enumerate(sections):
                for chunk_index, piece in enumerate(splitter.split_text(content)):
                    if len(piece.strip()) < 80:
                        continue

                    documents.append(f"[{topic} | {section}]\n{piece}")
                    metadatas.append(
                        {
                            "topic": topic,
                            "subjects": json_safe(front.get("subjects")),
                            "modules": json_safe(front.get("modules")),
                            "tags": json_safe(front.get("tags")),
                            "last_reviewed": json_safe(front.get("last_reviewed")),
                            "file": relative_file,
                            "section": section,
                        }
                    )
                    ids.append(
                        f"{relative_file}::s{section_index}::c{chunk_index}"
                    )

            if not documents:
                print(f"SKIP {relative_file}: no usable sections or chunks")
                continue

            prepared.append((relative_file, documents, metadatas, ids))
        except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
            print(f"ERROR {relative_file}: {exc}", file=sys.stderr)
            return 1

    if not prepared:
        print("No industry chunks were prepared.", file=sys.stderr)
        return 1

    init_db()

    for relative_file, documents, metadatas, ids in prepared:
        # Keep the current rows until every embedding batch for this file works.
        prepared_chunks: list[dict[str, Any]] = []
        for start in range(0, len(documents), BATCH_SIZE):
            end = start + BATCH_SIZE
            batch_documents = documents[start:end]
            try:
                embeddings = embed(batch_documents)
            except LocalModelError as exc:
                print(f"Cannot embed {relative_file}: {exc}", file=sys.stderr)
                return 1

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

        stored = replace_source_chunks(COLLECTION_NAME, relative_file, prepared_chunks)
        print(f"OK  {relative_file}: {stored} chunks -> app.db/{COLLECTION_NAME}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
