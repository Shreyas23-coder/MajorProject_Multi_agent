# 03 — PHASE 1 SPEC: Dual-Track RAG Study Assistant

> Read `01_PROJECT_CONTEXT.md` and `02_ARCHITECTURE_AND_TECH_STACK.md` first.
> Data preparation details (PDF → Markdown → SQLite chunks) are in `PDF_TO_SQLITE_PIPELINE.md`. This file defines the **agents, flow, output format and acceptance tests**.

---

## 1. Goal

A student types a question such as "Explain TCP congestion control". The system returns **one answer with two sections**:

1. **Concept (syllabus-aligned):** a clear bullet-point explanation from the student's own notes and textbooks, with citations.
2. **Industry view:** use local curated notes when available. The selected setting is `INDUSTRY_FALLBACK=opt_in`: this section remains local-only by default. Only after the student clicks **Add AI extra explanation** may Qwen provide up to five short bullets in a separate grey card labeled “Extra explanation (AI general knowledge, not from your notes or curated sources). It may contain mistakes; check your textbook.” Keep that card separate from Concept and never count it as verified; include no statistics or company claims.

Plus a footer with sources and a confidence badge. If the notes do not contain the answer, the system says so instead of guessing.

## 2. Data

- **Source:** typed (not scanned) PDFs of VTU notes, textbooks and syllabus, converted to markdown. No OCR needed.
- **SQLite logical collections**. All three share the `document_chunks` table in `app.db`; the `collection` column separates the datasets.

| Collection | Contents |
|---|---|
| `vtu_notes` | Notes and textbook chunks |
| `vtu_syllabus` | Syllabus chunks (module → topics) |
| `industry_trends` | Industry note chunks (Trend agent) |

- **Metadata on every chunk:** `subject, code, semester, module, type, file, page, heading`. Industry chunks: `topic, subjects, tags, last_reviewed, file`.
- **Embedding model:** `bge-m3`. **Distance:** cosine.
- **Search method:** apply metadata filters, then rank matching SQLite rows by cosine distance in Python. There is no approximate-nearest-neighbor index; record query latency with the complete dataset.
- **Chunking:** about 2,400 characters with 300 overlap, with the section heading prepended to each chunk's text.
- **Gate (M1):** write 20 real exam questions with the expected module. At least 16 must retrieve the right chunk in the top 5. Fix conversion or chunking before building agents.

## 3. Retrieval rules

1. Embed the **rewritten query** from the Planner.
2. Query `vtu_notes` for **top 8**, filtered by `subject` when the Planner found one (and by `module` if given). If the filtered search returns fewer than 3 results, retry without the module filter, then without the subject filter.
3. Query `vtu_syllabus` for **top 2** to confirm alignment (module and topic names).
4. **Relevance gate:** if the best cosine distance is worse than a threshold `T` (tune during the M1 test; start around 0.55 and adjust from real results), return NOT_FOUND without calling the Engineering LLM.
5. Optional improvement after the baseline works: hybrid search (BM25 + vectors) and a reranker. Do not build these first. If a full-data cosine scan is too slow, benchmark an approved indexed vector-store option before changing the storage design.

## 4. LangGraph state and flow

```python
class State(TypedDict):
    user_id: int
    query: str
    plan: dict            # from Planner
    eng_chunks: list      # retrieved notes chunks with metadata and distance
    eng_draft: dict       # Engineering output (JSON)
    trend_chunks: list
    trend_draft: dict
    formatted: dict       # Pedagogy output (final structure)
    validation: dict      # verdicts + passed flag
    retries: int
    final: dict           # what the API returns
```

```
START → planner ─┬→ engineering ─┐
                 └→ trend ───────┴→ pedagogy → validation ─┬ pass → END
                                                            ├ fail & retries<2 → engineering (with "do not repeat" claims) → pedagogy → validation
                                                            └ fail & retries>=2 → strip unsupported claims → END (badge: partially verified)
planner says out_of_scope or retrieval NOT_FOUND → END with a "Not found in your notes" message
```

Engineering and Trend run in parallel after the Planner (one GPU, so the speed-up is limited; measure it).

## 5. Agent contracts

All agents are plain Python functions in `phase1/agents.py` that take `State` and return a partial state update. All LLM output is **JSON**, parsed defensively (see `llm.py`).

### 5.1 Planner
- **Input:** `query` and the list of known subjects (from `manifest.yaml`).
- **Output:**
```json
{"in_scope": true, "subject": "Computer Networks", "module": 3,
 "topic": "TCP congestion control", "rewritten_query": "TCP congestion control slow start AIMD",
 "needs_industry": true}
```
- **Rules:** `subject` must be one of the known subjects or `null`. `module` is `null` unless the student says it. Greetings and non-academic requests → `in_scope: false`.

### 5.2 Engineering agent
- **Input:** `rewritten_query` and the retrieved chunks (each labeled with an id).
- **Prompt rules:** "Use ONLY the provided context. If the context is not enough, set `not_found` to true. Every bullet must reference the chunk ids that support it. Do not use outside knowledge."
- **Output:**
```json
{"not_found": false,
 "bullets": [{"text": "…", "chunks": ["CN_module3.md::p14::c2"]}],
 "exam_tips": ["Commonly asked as a 10-mark question…"],
 "key_terms": ["slow start", "AIMD"]}
```
- **Rules:** temperature 0.2. `exam_tips` are generic study hints and must not state facts that are not in the context. The UI converts chunk ids into citations like `[Computer Networks, Module 3, p.14]`.

### 5.3 Trend agent (local notes, optional AI extra)
- **Input:** `topic` and retrieved chunks from `industry_trends` (top 3, filtered by subject or topic tags).
- **Output:**
```json
{"available": true, "mode": "local_notes", "summary": "…",
 "sources": ["Data/trend/cloud_computing.md"]}
```
- **Rules:** use retrieved local files and cite their file names. The selected setting is `INDUSTRY_FALLBACK=opt_in`; keep the industry section local-only unless the student clicks **Add AI extra explanation**. If requested, show up to five short Qwen bullets in a separate grey card with the exact label “Extra explanation (AI general knowledge, not from your notes or curated sources). It may contain mistakes; check your textbook.” Keep this extra outside Concept and exclude it from verification; do not include statistics or company claims. If no local note is available, return `{"available": false}` for the industry section.

### 5.4 Pedagogy agent
- **Input:** `eng_draft`, `trend_draft`, the query.
- **Job:** arrange into the final format (section 6): friendly headings, bullets, a short "How to write this in the exam" tip, a "use it in your project" line. **It may rephrase, but it must not add new facts**, because Validation checks the final text.

### 5.5 Validation agent
- **Input:** `formatted` and the chunks.
- **Concept section:** split into claims (one per bullet). Ask the LLM, in **one call**, for a verdict per claim: `supported | partial | unsupported`, given the cited chunks. Fall back to per-claim calls if the batch JSON fails.
- **Industry section:** every local use case or example must be traceable to a retrieved industry file, and `sources` must be non-empty. The separately requested AI extra is labeled as general knowledge and is excluded from verification.
- **Output:** `{"passed": bool, "claims": [{"id": 1, "verdict": "supported"}], "unsupported_ids": []}`.
- **Retry rule:** if any concept claim is unsupported and `retries < 2`, send the list back to Engineering as "do not repeat these claims". After 2 retries, remove unsupported claims and set the badge to "partially verified".

## 6. Final response format (what the API returns and the UI renders)

```json
{
  "concept": {
    "title": "TCP congestion control",
    "bullets": [{"text": "…", "citations": ["Computer Networks, Module 3, p.14"]}],
    "exam_tip": "…",
    "key_terms": ["…"]
  },
  "industry": {
    "available": true,
    "use_cases": ["…"], "examples": [{"company": "…", "what": "…"}],
    "tools": ["…"], "case_study": "…", "project_idea": "…",
    "sources": ["cloud_computing.md"]
  },
  "sources": [{"subject": "…", "module": 3, "page": 14, "file": "…"}],
  "confidence": "high | medium | low",
  "validation": {"passed": true, "removed_claims": 0},
  "latency_seconds": 0.0
}
```

**UI layout, in this order:**
1. **Section 1: Concept (syllabus-aligned).** A ChatGPT-style bullet answer with citations and key terms.
2. **Section 2: In industry.** What the topic does in the real world, examples, tools, case study, project idea.
3. **Footer:** sources list, confidence badge, "Was this helpful?" thumbs.

**Confidence badge:** `high` = all claims supported and best distance well under T; `medium` = some claims removed or distance close to T; `low` = retries exhausted or fewer than 3 chunks.

**Progress events (SSE):** because validation runs last, the final text is not streamed. Instead stream status steps: "Understanding question…", "Searching your notes…", "Writing answer…", "Checking facts…", then send the final JSON.

## 7. Industry (Trend) corpus: local files, one per concept

Location: `Data/trend/*.md`. Start with **20 files**, grow to 50–100. Choose topics from the syllabus modules of the 3–4 most important subjects.

**Template (every file):**
```markdown
---
topic: Cloud Computing
subjects: [Cloud Computing, Computer Networks]
modules: [1, 2]
tags: [IaaS, PaaS, SaaS, virtualization]
last_reviewed: 2026-10
---
## What it is in industry (2–3 lines)
## How it works in a real system (step by step)
## Real-world examples (company → what they use it for)
## Tools and technologies
## Case study (short, with sourced numbers if any)
## Common problems in practice
## Career roles that use this
## Project idea for students
## Sources (URLs)
```

- Files may be drafted with an LLM, but **a human must verify examples and numbers against the listed sources**. The `Sources` section is mandatory.
- `scripts/03_ingest_trend.py` chunks by `##` section, embeds, and stores in SQLite's `industry_trends` logical collection with the front-matter metadata.
- Refresh `last_reviewed` each semester.

## 8. Student progress (SQLite)

```sql
CREATE TABLE study_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  ts TEXT NOT NULL,
  query TEXT NOT NULL,
  subject TEXT, module INTEGER, topic TEXT,
  confidence TEXT, validation_passed INTEGER,
  helpful INTEGER,              -- 1 thumbs up, 0 thumbs down, NULL no feedback
  final_json TEXT               -- saved answer for history
);
```

**Progress page shows:** questions asked per subject, topics covered, helpful ratio, recent history (re-open a past answer), and a "weak topics from your exams" list (from Phase 2) with a **Study this** button that pre-fills the question box.

## 9. Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/ask` | Body `{query}`. Returns an SSE stream of progress events, then the final JSON |
| POST | `/feedback` | Body `{event_id, helpful}` |
| GET | `/progress` | Aggregates and history for the logged-in student |
| GET | `/progress/event/{id}` | Re-open a saved answer |

## 10. Acceptance tests

1. Retrieval gate passes (≥16/20 correct in top 5).
2. A question clearly outside the notes returns "Not found in your notes", with no invented answer.
3. Every concept bullet has at least one citation that resolves to a real chunk.
4. Validation test: tamper with a draft by inserting a false claim → Validation marks it unsupported and it does not appear in the final answer.
5. A topic with an industry file shows the Industry section with sources; a topic without one shows "No industry note for this topic yet".
6. Two retries maximum; the graph never loops forever.
7. Latency is measured and recorded for 5 sample questions.
8. An LLM or JSON failure produces a friendly message, not a crash.

## 11. Out of scope for Phase 1 (future work)

Web search toggle for live industry data (design the Trend retrieval behind one function so it can be added later), hybrid search/reranker, multi-turn conversation memory, feedback-driven retraining.
