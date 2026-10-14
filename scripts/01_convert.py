"""Convert the engineering PDFs to page-marked Markdown.

Run from any directory with the project Python environment:
    python scripts/01_convert.py

The original PDFs are read from Data/engineering and never modified.
Generated files go to Data/Markdown, preserving any subfolder structure.
"""

from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = PROJECT_ROOT / "Data" / "engineering"
MARKDOWN_DIR = PROJECT_ROOT / "Data" / "Markdown"


def find_repeated_lines(pages: list[str], threshold: float = 0.30) -> set[str]:
    """Find likely repeated headers and footers across PDF pages."""
    counts: collections.Counter[str] = collections.Counter()
    for page in pages:
        for line in {line.strip() for line in page.splitlines() if line.strip()}:
            counts[line] += 1

    minimum = max(3, int(len(pages) * threshold))
    return {line for line, count in counts.items() if count >= minimum}


def clean_page(text: str, repeated_lines: set[str]) -> str:
    """Remove repeated page furniture and isolated page numbers."""
    kept: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped in repeated_lines:
            continue
        if re.fullmatch(r"(page\s*)?\d{1,4}", stripped, flags=re.IGNORECASE):
            continue
        kept.append(line)

    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def main() -> int:
    if not PDF_DIR.is_dir():
        print(f"PDF source folder was not found: {PDF_DIR}", file=sys.stderr)
        return 1

    pdfs = sorted(
        (
            path
            for path in PDF_DIR.rglob("*")
            if path.is_file() and path.suffix.lower() == ".pdf"
        ),
        key=lambda path: str(path).casefold(),
    )
    if not pdfs:
        print(f"No PDF files found under {PDF_DIR}", file=sys.stderr)
        return 1

    try:
        import pymupdf4llm
    except ImportError:
        print(
            "pymupdf4llm is not installed in this environment. "
            "Set up the approved, hash-locked project environment first.",
            file=sys.stderr,
        )
        return 2

    MARKDOWN_DIR.mkdir(parents=True, exist_ok=True)
    failed = 0

    for pdf_path in pdfs:
        try:
            page_chunks = pymupdf4llm.to_markdown(
                str(pdf_path),
                page_chunks=True,
                use_ocr=False,
            )
            pages = [str(chunk.get("text", "")) for chunk in page_chunks]
            if not pages:
                print(
                    f"SKIP {pdf_path.name}: converter returned no pages",
                    file=sys.stderr,
                )
                failed += 1
                continue

            repeated = find_repeated_lines(pages)
            rendered_pages = [
                f"\n<!-- page:{page_number} -->\n{clean_page(page, repeated)}"
                for page_number, page in enumerate(pages, start=1)
            ]

            relative_pdf = pdf_path.relative_to(PDF_DIR)
            output_path = (MARKDOWN_DIR / relative_pdf).with_suffix(".md")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text("".join(rendered_pages), encoding="utf-8")

            print(
                f"OK  {relative_pdf} -> "
                f"{output_path.relative_to(MARKDOWN_DIR)} ({len(pages)} pages)"
            )
        except Exception as exc:
            failed += 1
            print(f"ERROR {pdf_path.name}: {exc}", file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())