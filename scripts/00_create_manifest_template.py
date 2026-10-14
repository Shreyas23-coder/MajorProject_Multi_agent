"""Create a safe manifest template from the current engineering PDF filenames.

This uses only the Python standard library. It does not inspect or alter PDFs.
It refuses to replace a manifest that already contains YAML entries.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = PROJECT_ROOT / "Data" / "engineering"
MANIFEST_PATH = PROJECT_ROOT / "Data" / "manifest.yaml"


def main() -> int:
    if not PDF_DIR.is_dir():
        raise SystemExit(f"PDF folder not found: {PDF_DIR}")

    existing = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.exists() else ""
    if any(line.lstrip().startswith("- file:") for line in existing.splitlines()):
        raise SystemExit(
            "Manifest already has entries; refusing to overwrite it. "
            "Edit it manually or save a backup before regenerating."
        )

    pdfs = sorted(
        (
            path
            for path in PDF_DIR.rglob("*")
            if path.is_file() and path.suffix.lower() == ".pdf"
        ),
        key=lambda path: str(path).casefold(),
    )
    if not pdfs:
        raise SystemExit(f"No PDFs found under {PDF_DIR}")

    lines = [
        "# Generated filename template. Review and replace every TODO value.",
        "# One entry per converted Markdown file under Data/Markdown.",
        "# Do not ingest until subject, code, semester, module, and type are confirmed.",
        "",
    ]

    for pdf in pdfs:
        markdown_name = pdf.relative_to(PDF_DIR).with_suffix(".md").as_posix()
        lines.extend(
            [
                f"- file: {json.dumps(markdown_name, ensure_ascii=False)}",
                "  subject: TODO",
                "  code: TODO",
                "  semester: TODO",
                "  module: TODO",
                "  type: TODO",
                "",
            ]
        )

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {len(pdfs)} filename entries to {MANIFEST_PATH}")
    print("Metadata is TODO on purpose; confirm it before ingestion.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())