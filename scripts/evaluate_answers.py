"""Compare v1 and v2 answer quality from the reviewed answer evaluation CSV.

Usage: python scripts/evaluate_answers.py
This calls the graph directly; it never writes study history to app.db.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT
from app.phase1.answer_v2 import number_and_acronym_tokens, section_claims
from app.phase1.graph import GRAPH

EVAL_PATH = PROJECT_ROOT / "Data" / "QuestionBank" / "answer_eval.csv"


def _run(query: str, answer_v2: bool) -> tuple[dict[str, Any], dict[str, Any], float]:
    state: dict[str, Any] = {"query": query, "retries": 0, "answer_v2": answer_v2}
    started = time.perf_counter()
    for update in GRAPH.stream(state, stream_mode="updates"):
        for partial in update.values():
            if isinstance(partial, dict):
                state.update(partial)
    return dict(state.get("final") or {}), state, time.perf_counter() - started


def _claims(answer: dict[str, Any]) -> list[tuple[str, list[str]]]:
    structured = answer.get("answer")
    if isinstance(structured, dict):
        claims = [(str(structured.get("summary", "")), structured.get("summary_cites", []))]
        claims.extend((item["claim"], item["cites"]) for item in section_claims(structured.get("sections", [])))
        return [(text, cites) for text, cites in claims if text.strip()]
    concept = answer.get("concept", {})
    return [
        (str(bullet.get("text", "")), ["legacy"] if bullet.get("citations") else [])
        for bullet in concept.get("bullets", [])
        if isinstance(bullet, dict)
    ]


def _metrics(answer: dict[str, Any], state: dict[str, Any], row: dict[str, str], answer_v2: bool, latency: float) -> dict[str, Any]:
    claims = _claims(answer)
    citation_ids = {item.get("id") for item in answer.get("citation_chunks", []) if isinstance(item, dict)}
    if not answer_v2:
        citation_ids = {"legacy"}
    cited = sum(bool(cites) and (not answer_v2 or all(cite in citation_ids for cite in cites)) for _, cites in claims)
    citation_coverage = cited / len(claims) if claims else 1.0

    chunk_map = {chunk.get("id"): str(chunk.get("document", "")) for chunk in state.get("eng_chunks", [])}
    if answer_v2:
        chunk_map = {item.get("id"): str(item.get("excerpt", "")) for item in answer.get("citation_chunks", []) if isinstance(item, dict)}
    draft_map = {
        bullet.get("text", ""): bullet.get("chunks", [])
        for bullet in state.get("eng_draft", {}).get("bullets", [])
        if isinstance(bullet, dict)
    }
    grounded = 0
    groundable = 0
    for text, cites in claims:
        cited_texts: list[str] = []
        if answer_v2:
            cited_texts = [chunk_map[cite] for cite in cites if cite in chunk_map]
        else:
            stored_ids = draft_map.get(text, [])
            cited_texts = [chunk_map[chunk_id] for chunk_id in stored_ids if chunk_id in chunk_map]
        if not cited_texts:
            continue
        groundable += 1
        needed_numbers, needed_acronyms = number_and_acronym_tokens(text)
        available_numbers, available_acronyms = number_and_acronym_tokens("\n".join(cited_texts))
        if all(token in available_numbers for token in needed_numbers) and all(token in available_acronyms for token in needed_acronyms):
            grounded += 1

    refused = "not found in your notes" in str(answer.get("message", "")).casefold() or "answers questions about" in str(answer.get("message", "")).casefold()
    should_refuse = row.get("should_refuse", "no").strip().casefold() == "yes"
    refusal_correct = refused == should_refuse

    expected_mode = row.get("expected_mode", "").strip()
    actual_mode = answer.get("mode")
    mode_ok: bool | None = None
    if answer_v2 and expected_mode:
        mode_ok = actual_mode == expected_mode
        if mode_ok and expected_mode == "compare":
            sections = answer.get("answer", {}).get("sections", [])
            mode_ok = any(section.get("type") == "table" for section in sections)

    expected_sources = {
        value.strip().casefold()
        for value in row.get("expected_pages_or_topics", "").split(";")
        if value.strip()
    }
    actual_sources = {
        str(source.get("file", "")).casefold()
        for source in answer.get("sources", [])
        if isinstance(source, dict)
    }
    expected_source_hit = not expected_sources or bool(expected_sources & actual_sources)
    return {
        "question": row["question"],
        "citation_coverage": round(citation_coverage, 3),
        "number_grounding": round(grounded / groundable, 3) if groundable else None,
        "refusal_correct": refusal_correct,
        "mode_compliant": mode_ok,
        "expected_source_hit": expected_source_hit,
        "latency_seconds": round(latency, 2),
    }


def main() -> int:
    with EVAL_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit(f"No questions found in {EVAL_PATH}")

    report: dict[str, list[dict[str, Any]]] = {"v1": [], "v2": []}
    for index, row in enumerate(rows, start=1):
        print(f"[{index}/{len(rows)}] {row['question']}")
        for label, enabled in (("v1", False), ("v2", True)):
            final, state, latency = _run(row["question"], enabled)
            report[label].append(_metrics(final, state, row, enabled, latency))
            result = report[label][-1]
            print(f"  {label}: {json.dumps(result, ensure_ascii=False)}")
    print("\nSummary (review and save these results to Docs/QUALITY_REPORT.md):")
    for label, results in report.items():
        print(
            f"{label}: citation={sum(item['citation_coverage'] for item in results) / len(results):.1%}, "
            f"refusal={sum(item['refusal_correct'] for item in results)}/{len(results)}, "
            f"expected_source={sum(item['expected_source_hit'] for item in results)}/{len(results)}, "
            f"latency={sum(item['latency_seconds'] for item in results) / len(results):.2f}s"
        )
        if label == "v2":
            mode_rows = [item for item in results if item["mode_compliant"] is not None]
            if mode_rows:
                print(f"  mode compliance={sum(item['mode_compliant'] for item in mode_rows)}/{len(mode_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

