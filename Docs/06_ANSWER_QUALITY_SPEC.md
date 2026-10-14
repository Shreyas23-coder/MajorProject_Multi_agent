# 06 — ANSWER QUALITY SPEC (Phase 1 study assistant)

> Read `AGENTS.md` first. This file defines **how study answers must look and how the agents must behave**, so answers are exam-ready, clear and still grounded in the student's own notes.
> It **adds to** `Docs/03_PHASE1_SPEC.md`. For answer format and agent behavior, this file wins. Retrieval storage stays in SQLite (no ChromaDB).

---

## 0. Scope and non-goals

**In scope:** answer modes and templates, planner/retrieval/engineering/pedagogy/validation changes, citation display, runtime prompt wording, an answer evaluation harness, and a checklist to prove each agent works.

**Not in scope (do not do these):**
- **No model training or fine-tuning of weights.** See section 1.
- No new vector database, no ChromaDB, no new dependency without `Docs/05_SECURE_INSTALL_PROTOCOL.md`.
- No changes to Ollama or model settings (`app/config.py`, `app/llm.py`) without asking the owner first.
- No removal of existing API fields or UI element IDs until the new UI ships.

## 1. What "fine-tuning the answers" means in this project

The owner wants the answers to be better shaped than raw retrieval output. That is done by **shaping the pipeline**, not by training the model:

| Technique | What it does here |
|---|---|
| **Answer modes and templates** | Each question type (quick, explain, exam, compare) gets a fixed structure |
| **Better retrieval** | Sub-queries and neighbor chunks so the model sees the full topic |
| **Structured output** | The model returns JSON items with citations. Code renders the layout |
| **Few-shot examples** | One or two gold examples inside the prompt lock the format |
| **Validation** | Deterministic checks plus claim checking remove unsupported content |
| **Evaluation set** | 20+ golden questions measure quality before and after each change |

**Why not train (fine-tune) the model weights:** it needs a training dataset you do not have yet, heavy GPU memory (this laptop has 8 GB VRAM), and it teaches style but not facts. A trained model can still invent content and cannot reliably cite page numbers. Your grounding promise depends on retrieval and validation, so those are the places to invest. Revisit style-only fine-tuning later, after the evaluation set shows what is still wrong.

## 2. Diagnosis of the current output (LAN vs WAN sample)

| Observation | Problem | Fix (section) |
|---|---|---|
| Source text is glued to sentences ("...organization.Source: Computer Networks, page 7") | Citations are mixed into the answer text | Separate citation field, rendered as chips (5) |
| "LAN and WAN differences" answered as 3 bullets | A comparison question needs a **table** | Compare mode (3, 4) |
| Only 3 points; no definitions section | Too thin for a typical 5 or 10-mark "differences" question | Sub-queries, mode templates (3, 4) |
| Exam tip is generic ("Remember the key characteristics...") | Not actionable | Tip must say how to **write** the answer (3) |
| Sources listed as pages 7, 9, 8 | Unsorted, repeated per file | Sort by page, merge duplicates (5) |
| Page numbers may be PDF page index, not the printed page number | Student may look in the wrong place | Label "PDF p.9" (5) |
| Industry section is good but source shown as a file path | Not student-friendly | Show a readable label (5, 7) |
| Industry section may fall back to model knowledge | Mixes unverified text with curated notes | `INDUSTRY_FALLBACK` setting with a separate labeled card (4.4) |

## 3. Answer modes

The Planner chooses a **mode** (and **marks**, if the student says so). The UI can override it with a selector: **Quick · Explain · Exam (2/5/10 marks) · Compare**.

| Mode | When | Structure |
|---|---|---|
| `short` | "what is", "define", "in one line" | One-sentence answer first, then at most 3 bullets, then key terms |
| `explain` (default) | "explain", "how does", "why" | Direct answer first, then numbered points, simple example **only if in the notes**, key terms |
| `exam` | "write short note", "discuss", "explain in N marks", or marks selected | Definition, then numbered headed points, formula or diagram description if in the notes, key terms, exam tip |
| `compare` | "difference between", "differentiate", "compare", "vs" | One-line answer, **definitions of each**, a **comparison table**, exam tip, key terms |

**Mode selection (code first, LLM second):** match keywords with simple code rules (these are deterministic and testable). Use the LLM only when no rule matches. The UI selector always wins.

**Depth guide for exam mode (style targets, not VTU rules; the owner can change them in config):**

| Marks | Target | Layout |
|---|---|---|
| 2 | 2 to 3 points | Definition plus one or two key features |
| 5 | about 5 to 6 points | Definition, headed points, one example if available |
| 10 | about 8 to 10 points under 3 to 4 sub-headings | Definition, classification/types, working/steps, advantages/limits, example |

**Never pad.** If the retrieved notes support fewer points than the target, return fewer and list what is missing under `not_covered` (see 4.3). Honesty beats length.

**Exam tip rule:** one actionable sentence about **how to write** the answer (structure, what to include, what to draw). It must not state new facts. Example: "For a 5-mark differences question, write a one-line definition of each, then a table with at least 4 aspects."

## 4. Pipeline changes (implement behind `ANSWER_V2`, default off)

### 4.1 Planner
Extend the planner output (keep existing fields):

```json
{"in_scope": true, "subject": "Computer Networks", "module": null,
 "topic": "LAN vs WAN", "mode": "compare", "marks": 5,
 "entities": ["LAN", "WAN"],
 "sub_queries": ["LAN definition characteristics", "WAN definition characteristics", "difference between LAN and WAN"],
 "rewritten_query": "...", "needs_industry": true}
```
- `mode`, `marks`, `entities` come from rules first.
- `sub_queries`: for compare questions one per entity plus one for the comparison; otherwise 1 to 2.
- Off-topic questions: `in_scope: false`.

### 4.2 Retrieval
1. Retrieve per sub-query, then **merge and deduplicate** by chunk id, keeping the best distance.
2. Include **adjacent chunks** (previous and next in the same file and page range) for the top 2 hits, because definitions often continue on the next chunk.
3. Keep the existing relevance gate. If nothing passes, return the not-found answer without calling the Engineering LLM.
4. Cap the total context sent to the model to what fits the current `num_ctx`. **Read the current setting and report it. Do not change it without asking.** If the context is too small for the merged chunks, shrink the number of chunks, not the rules.
5. Assign each chunk a short id (`c1`, `c2`, ...) for this request. These ids are what the model cites.

### 4.3 Engineering agent
Returns JSON only. Every item must carry `cites` (chunk ids). Items without a citation are dropped by code.

```json
{"not_found": false,
 "summary": "one-line direct answer",
 "sections": [
   {"type": "definitions", "heading": "Definitions", "items": [{"text": "...", "cites": ["c1"]}]},
   {"type": "table", "heading": "Differences", "columns": ["Aspect", "LAN", "WAN"],
    "rows": [{"cells": ["Coverage", "...", "..."], "cites": ["c1", "c2"]}]},
   {"type": "points", "heading": "Key points", "items": [{"text": "...", "cites": ["c3"]}]}
 ],
 "key_terms": ["..."],
 "not_covered": ["typical examples", "cost"]}
```
- `not_covered` lists aspects the question implies but the notes did not provide. The UI shows them as "Not in your retrieved notes: ...".
- A table cell the notes do not support is **omitted** (drop the row), not guessed.

### 4.4 Trend / industry agent (local only)
- Uses only retrieved curated notes from `Data/trend`. Show a readable label such as "Curated note: LAN and WAN in industry", plus the `Sources` URLs and `last_reviewed` from the note.
- When no local note matches, return exactly: **"Not stated in the provided sources."**
- **Owner decision:** the code currently lets Qwen add general knowledge when no local note matches. Control it with the config setting `INDUSTRY_FALLBACK = off | opt_in | labeled`:
  - `off`: show the sentence above. Nothing from model memory.
  - `opt_in` (**recommended compromise**): no model-memory text by default. The industry card shows a button **"Add AI extra explanation"**. Only when the student clicks it does Qwen write the extra text.
  - `labeled`: Qwen writes the extra text automatically whenever no local note matches.
  - **Rules for `opt_in` and `labeled`:**
    1. The extra text appears only in a **separate grey card** titled "Extra explanation (AI general knowledge, not from your notes or curated sources). It may contain mistakes; check your textbook."
    2. It is **never** placed in the Concept section and never mixed into a curated note's text.
    3. Validation does **not** count it as verified, and the confidence badge ignores it.
    4. It is short (at most 5 bullets) and general. The prompt forbids specific statistics, dates, company claims and citations.
  - **Default is `off` until the owner confirms a choice in the session.** The owner is leaning toward `opt_in`.

### 4.5 Pedagogy agent
**Make layout a code job, not an LLM job.** Small local models often break formatting (tables, bullets, citations).
- The LLM receives the Engineering JSON and rewrites **only the `text` and `cells` fields** in simpler English (short sentences, technical terms kept).
- It must not change numbers, technical terms, item order, item count or `cites`. Code verifies this (see 4.6, check D5) and falls back to the original text if the check fails.
- It adds `exam_tip` (rule in section 3).
- The front end renders headings, bullets, tables and chips from the JSON.
- For `short` mode, skip the Pedagogy LLM call to save time.

### 4.6 Validation agent (the "evaluation" or fact-check agent)
Two layers, run on the final text the student will see.

**Deterministic checks (code, run first):**
- D1. Every item has at least one `cites` id, and every id exists in this request's chunk list.
- D2. Every number, unit and acronym in an item also appears in the text of its cited chunks.
- D3. No item or cell is empty; table row cells match the column count.
- D4. Cited pages come from chunk metadata, never from model text.
- D5. After Pedagogy: counts, numbers, terms and `cites` are unchanged versus the Engineering output.
- D6. No filler such as "As an AI", "I think", or invented source names.

**LLM claim check (one batched call):** for each item with its cited chunk text, label `supported`, `partial` or `unsupported`. `supported` only if the chunk states it.

**Actions:** remove unsupported items (and table rows). If more than a configured share of items is removed (start at 30%), regenerate once with the removed claims listed as "do not repeat". After 2 total attempts, return what is supported with `validation.passed = false` and a "partially verified" badge. Never loop more than twice.

### 4.7 Final response (v2, added fields only)

```json
{
  "mode": "compare", "marks": 5, "title": "LAN vs WAN",
  "answer": {"summary": "...", "sections": [...], "exam_tip": "...", "key_terms": ["..."], "not_covered": ["..."]},
  "industry": {"available": true, "label": "Curated note: LAN and WAN in industry", "text": "...", "sources": ["https://..."], "last_reviewed": "2026-10"},
  "sources": [{"id": "c1", "subject": "Computer Networks", "file": "CN_notes.md", "page": 7}],
  "validation": {"claims_checked": 7, "supported": 7, "removed": 0, "passed": true},
  "confidence": "high",
  "latency_seconds": 0.0
}
```
Keep every field the current UI already reads until the new UI replaces it.

## 5. Citation rules
1. Citations are **data**, never text inside sentences. The model returns chunk ids. Code looks up subject, file and page.
2. Render as small chips near the item (for example `CN p.7`), clickable to a **source drawer** that shows the chunk excerpt.
3. Sources list at the bottom: **deduplicate and sort by file, then page.**
4. **Page semantics:** the stored page is the **PDF page index**, which can differ from the printed page number in a textbook. Label it "PDF p.9". Optionally store an offset per file in the manifest to show the printed number as well.
5. Never show a page number that is not in chunk metadata.

## 6. Runtime prompts (recommended wording; adapt to the existing code, keep each short)

Small local models follow short, concrete prompts better than long policy documents. Do **not** load `answering_style_profile.md` into the runtime prompt. Use these distilled rules.

### 6.1 Engineering system prompt (JSON out)
```
You are a VTU study assistant. Answer ONLY from the numbered CONTEXT chunks below.
Rules:
1. Every item MUST list the chunk ids that support it, like "cites": ["c2"]. No citation means do not write the item.
2. Use only facts stated in the chunks. Do NOT add examples, numbers or definitions from memory.
3. If the chunks do not cover something the question needs, put it in "not_covered". If nothing is relevant, return {"not_found": true}.
4. Plain English, short sentences. Keep technical terms exactly as written in the chunks.
5. Start with a one-line direct answer in "summary".
6. Output valid JSON only, following the schema for MODE.
```
Then append the schema for the mode and **one gold example** (section 7).

### 6.2 Pedagogy system prompt (JSON in, JSON out)
```
Rewrite each "text" and each table cell in simpler English. Max 20 words per sentence.
Do NOT change numbers, technical terms, the number of items, the order, or "cites".
Do NOT add facts. Then write "exam_tip": one sentence on how to write this answer in an exam (structure only, no new facts).
Output the same JSON plus "exam_tip".
```

### 6.3 Validation prompt (batched)
```
For each claim, using only its cited chunk text, answer "supported", "partial" or "unsupported".
"supported" only if the chunk states the claim. Output JSON: [{"id": 1, "verdict": "..."}]
```

## 7. Gold examples (format illustrations)

**These facts come from the sample retrieval pasted by the owner and are only here to lock the format.** Real tests must use real chunks.

**Question:** "Difference between LAN and WAN" (mode `compare`, 5 marks)

```json
{
 "not_found": false,
 "summary": "A LAN covers a small area such as a home, office or campus, while a WAN covers a large area and connects multiple LANs.",
 "sections": [
  {"type": "definitions", "heading": "Definitions", "items": [
   {"text": "LAN (Local Area Network): covers a limited area such as a home, office or campus, has high data transfer rates and is usually owned and managed by one organization.", "cites": ["c1"]},
   {"text": "WAN (Wide Area Network): covers a large geographical area such as a city, country or the world, and connects multiple LANs.", "cites": ["c3"]}]},
  {"type": "table", "heading": "Differences", "columns": ["Aspect", "LAN", "WAN"], "rows": [
   {"cells": ["Coverage", "Limited area (home, office, campus)", "Large area (city, country, global)"], "cites": ["c1", "c3"]},
   {"cells": ["Data transfer rate", "High", "Often slower"], "cites": ["c1", "c3"]},
   {"cells": ["Ownership", "Usually one organization", "Managed by multiple entities"], "cites": ["c1", "c3"]},
   {"cells": ["Devices", "Smart switches forward packets only to the destination host", "Routers over public or private links, with dynamic routing between nodes"], "cites": ["c2", "c3"]}]}
 ],
 "key_terms": ["LAN", "WAN", "switch", "router", "data transfer rate"],
 "not_covered": ["typical examples", "cost"]
}
```
Expected exam tip after Pedagogy: "For a 5-mark differences question, write a one-line definition of each, then a table with at least 4 aspects."

**Not-found example:** `{"not_found": true}` renders as "Not found in your notes. Try another wording or check your textbook." No invented answer.

## 8. How to prove each agent works (verification checklist)

First create a **read-only trace tool**: `scripts/trace_question.py "question text"` prints, for one question, each agent's input and output, the retrieved chunk ids with distances and pages, and the time taken per step. It must not write to `app.db`.

| Agent | Test | Pass condition |
|---|---|---|
| Planner | "Difference between LAN and WAN for 5 marks" | mode `compare`, marks 5, entities LAN and WAN, 3 sub-queries |
| Planner | "recipe for biryani" | `in_scope: false` |
| Retrieval | Each golden question | Expected pages appear in the retrieved set; duplicates removed |
| Engineering | A question the notes do not cover | `not_found: true`, no invented content |
| Engineering | Any covered question | Every item has valid `cites`; no uncited text |
| Trend | A topic with a curated note | Note label, sources and `last_reviewed` shown |
| Trend | A topic without a note | Exactly "Not stated in the provided sources." (or the separate grey extra-explanation card when `opt_in` or `labeled` is enabled) |
| Pedagogy | Compare its output with Engineering's | Same item count, numbers, terms, cites; simpler wording |
| Validation | Insert a false sentence into a draft (test fixture) | It is flagged and removed |
| Validation | Change a number inside a draft | D2 flags it |
| Phase 2 grading | Existing `tests/test_grading.py` | Passes; grading uses no LLM |
| Phase 2 coding runner | Existing `tests/test_runner.py` | Timeout and restricted-import cases pass |

Write the results into `Docs/QUALITY_REPORT.md`. **Do not write "works" for anything that was not run.**

## 9. Answer evaluation harness

1. Create `Data/QuestionBank/answer_eval.csv` (the owner already has `retrieval_eval.csv` with 20 questions; extend it). Columns: `question, expected_mode, expected_marks, expected_pages_or_topics, should_refuse`. Include some off-syllabus questions (`should_refuse = yes`).
2. Create `scripts/evaluate_answers.py` that runs each question through the pipeline (v1 and v2) and records:
   - citation coverage (share of items with a valid citation)
   - number grounding (share of numbers found in cited chunks)
   - refusal correctness on off-syllabus questions
   - mode compliance (compare questions produce a table)
   - latency per question
3. **Manual rubric**, scored by the owner from 1 to 5 on 10 sampled answers: clarity, completeness for exam use, correctness, citation usefulness.
4. **Proposed pass targets** (adjust if the owner wants): 100% citation coverage, 100% number grounding, 100% refusal on off-syllabus, at least 90% mode compliance, average rubric score 4 or above.
5. Run **v1 first (baseline)**, then v2, and report both in `Docs/QUALITY_REPORT.md`.

## 10. Rollout and safety
- Work on a git branch (`answer-v2`). Implement behind `ANSWER_V2` (default off). Compare v1 and v2 on the evaluation set.
- Only after the owner approves the comparison, switch the default to on. Keep the flag so rollback is one line.
- Record latency before and after. If v2 is more than about 40% slower than v1 on average, report it and ask the owner before shipping.
- Do not modify `Data/engineering`, `Data/trend`, `app.db`, `.env` or model settings.
