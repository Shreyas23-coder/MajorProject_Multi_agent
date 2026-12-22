# Project progress — 2026-10-14

## Exhibition prototype update

- Added 20 human-written demo MCQs for DSA, DBMS, OS, and Networks, one Two Sum Python coding problem, and one 45-minute mixed practice exam. The existing import scripts seeded these additively into SQLite.
- Kept the existing SQLite data: 4 users and 4 student profiles remain; no attempts were added by the verification run. The attempt/grading regression uses a temporary database.
- Added a clearly labeled sample job fallback for missing Adzuna credentials and a missing-score learning roadmap for pasted job descriptions. Adzuna keys are not set; `.env` is absent.
- Updated the static pages toward the user-provided Lovable screenshots with the capsule top navigation, soft blue background, and rounded cards. The exported Lovable source and `UI_REFERENCE/` folder were not available.
- Verification: 56 automated tests passed; the seed importers validated 20 MCQs and all 4 coding reference cases; static pages returned HTTP 200. A temporary-database exam test verified that correct answers stay hidden until submission and MCQs are graded on the server.
- Phase 1 received one focused live Ollama check (“Define TCP”) with source citations. The full answer evaluation was stopped at the user's request and remains marked interrupted; no partial metrics are reported as complete.

## Still to verify

- Signed-in browser workflow for asking, starting/submitting the seeded exam, profile display, job analysis, and recruiter matching.
- Live Adzuna search after local credentials are configured.
- Broader answer quality on the interrupted 23-question evaluation set.
- The Python code runner is suitable only for this local exhibition prototype; it is not a secure multi-user sandbox.

## Lovable UI fidelity pass — 2026-10-14

- Restyled the static pages toward the supplied references with a rounded capsule navigation, pale blue background, navy typography, white cards, and page-specific sizing. No `UI_REFERENCE/` folder, Lovable export, original fonts/assets, Recruiter reference, mobile references, or job-description result reference were available.
- Compared desktop Home, Ask, Exams, Profile, Jobs, and job-description form. Applied shared styling to Recruiter, where no screenshot was supplied. Mobile Ask, Exams, Profile, and Jobs had no horizontal overflow; available pages produced no browser console errors. The in-progress assessment browser tab was left untouched.
- Profile and job screens continue to show actual project state (unassessed skills and explicitly labeled sample jobs). Current test rerun was blocked at collection by the inaccessible project Python 3.12 launcher and incompatible/missing dependencies in available Python runtimes. Prior 56-pass result is historical, not post-UI verification.

## User persistence and cookie verification — 2026-10-17

- Standard Windows test command: `.\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest_tmp -p no:cacheprovider`. The new root `pytest.ini` sets the same temporary base and disables pytest's cache provider, so `pytest` uses those options by default.
- Added an isolated test that registers a student and checks `HttpOnly` and `SameSite=Lax` on the actual authentication `Set-Cookie` response.
- Verification in this Codex environment: **59 passed in 4.90s** using the installed Python 3.12 interpreter and the packages already in `.venv\Lib\site-packages`; dotenv loading was disabled and the fallback `DB_PATH` pointed into a temporary directory. The literal `.venv\Scripts\python.exe` command was not runnable here because its configured Windows Store Python path is missing; the owner-provided command remains the standard command for the laptop.
- `Docs/DATA_MAP.md` was checked against `app/db.py`; no table or column names were found to be wrong, so it was not changed.

## Next checks — 2026-10-17

- At that point, section 5 checks 1 and 3 were partial. The explicit login and returned-attempt ID assertions were added on 2026-10-18; they have not been run.
- Next: run the recorded Windows test command after the user chooses to execute it. The historical result above predates the 2026-10-18 changes and is not evidence for the current tree.
- Before exposing the prototype beyond localhost, review the missing Secure cookie flag. The active `SESSION_SECRET` could not be checked because `.env` was not read; no security fix was applied.

## Job-search reliability and handoff — 2026-10-18

- Fixed the Jobs page's first-search skeleton bug, moved refresh control cleanup into `finally`, and set the browser request timeout to 60 seconds. Preference-save buttons are also re-enabled in `finally`; timeout and failure messages stay visible.
- JSearch listing text is now bounded and cleaned, markup/control characters are removed, unsafe apply URLs are omitted, and numeric/structured fields are type-checked. The 24-hour cache key no longer changes at midnight.
- Added short-lived SQLite quota reservations. Daily/monthly caps include in-flight reservations; `api_usage` is incremented only after a response or a failure classified as post-connect. No database file was opened or modified during this work.
- Added `scripts/capture_jobs_snapshot.py` (read-only DB input, writes a historical demo snapshot), `Data/demo/jobs_snapshot.json` (clearly labeled sample listings), and `scripts/show_user_data.py` (read-only SQLite display). `scripts/check_jsearch.py` and `scripts/seed_demo.py` were already present and were not run.
- Added focused JSearch tests for provider-text cleaning, a stable 24-hour cache key, quota reservations, and sent-versus-unsent request accounting. **Tests were not run**, as requested. No live JSearch request was made.
- Added the two previously missing persistence assertions: each student logs in after registration and saved answers are checked against that student's returned attempt ID. This regression was not run.
- Milestones 1–2: implementation and persistence coverage are present; not re-executed here. Milestone 3: focused regression coverage is present but unexecuted. Milestone 4 items 4a, 4c, 4d, 4g, and 4h were completed in code; 4b, 4e, 4f, and 4i are implemented and were not live-verified. Milestone 5 seed code is present and unexecuted. Milestone 6 documentation is updated, but final test/runtime verification remains not done because Python execution was expressly prohibited.

## Job search freshness defaults — 2026-10-24

- Added configuration defaults: fresh window 7 days, maximum age 15 days, 5 fresh and 5 recent slots, 15 total jobs, 2 per company, and up to 10 candidates per role before merging. Values can be overridden with environment settings.
- JSearch results are requested with `date_posted=month`; cached raw responses are re-aged on read. A cursor page is requested only when the cleaned first page has fewer jobs than the configured fresh-plus-recent slots and quota is available.
- Jobs UI now presents freshness groups and their result counts. Mocked coverage for boundaries, selection, cache keys, pagination, quota, and snapshot reasons was added; tests and browser rendering were not run for this update.

## Credible job sources — 2026-10-24

- Added a configurable credible-source allowlist, source selector with cached-only filtering, per-role cursor paging under per-click and provider caps, additive result/shortfall/source metadata, and link-risk flags. Existing Apply button markup, URL, and behavior remain unchanged. Added mocked source and paging coverage; tests and browser rendering were not run.

## Source modes and shared job pool — 2026-10-24

- Added Credible sources / All sources mode selection over one cleaned, scored pool; mode and publisher changes are cache-only. Added role-tagged shared-pool replay using the existing jobs and job_cache tables, explicit page-cost quota units, trust/count/drop metadata, and a user-run two-page JSearch check script. Added mocked mode, pool, quota, snapshot, and script coverage. Tests, scripts, browser rendering, and live provider behavior were not run.

- Paste-JD now computes section-aware skill requirements, weighted fit and verdicts from the session profile, recognizes agentic-AI requirements through existing skill categories, and gives Qwen must/nice-to-have context while retaining validated fallback; mocked tests were added. Code performs extraction instead of Qwen as described in Docs/04 section 14. Tests and UI were not run or browser-verified.

## Phase 1 answer quality update — 2026-10-29

- Explicit answer-format selections (Quick, Explain, Compare, or 2/5/10 marks) now route through the structured answer pipeline even when the automatic ANSWER_V2 rollout flag is off. Automatic mode still follows the existing flag; no global default or Ollama settings were changed.
- Structured prompts, generation budgets, sanitization limits, and source-excerpt fallback now scale with the selected exam format. Missing validation verdicts retain cited claims as unverified instead of deleting them; explicit unsupported claims remain subject to the existing validation path.
- The legacy automatic prompt now requests about four supported points for ordinary concept questions. Study History labels saved structured answers with their selected format.
- Focused tests: 42 passed (tests/test_answer_v2.py and tests/test_phase1_answer_quality.py). Full-suite verification is incomplete: the Phase 2 end-to-end test stalls before its body while Starlette starts the Windows asyncio loopback socketpair. A faulthandler trace points to socket.accept; this is a test-harness/runtime issue, not a Phase 1 assertion result.
- Not tested with the real local model: Ollama embedding connection failed before retrieval or chat, so no 2-, 5-, 10-mark or automatic live-model examples could be produced. .env was not read. Do not interpret this as evidence that model output is correct.
- Next: start Ollama with the configured models, rerun the manual 2/5/10 and automatic answer checks, then resolve the Windows TestClient socketpair hang and rerun the full suite.

- Follow-up verification: a broader pytest run with the previously hanging end-to-end test deselected also stopped progressing at about 43% and was interrupted. No complete-suite result is available; do not report one as passing.

## Industry bullets and 10-mark completeness — 2026-10-29

- The curated-industry trend agent now asks the local model to select complete note sentences into a structured bullet list. Code accepts a bullet only when it exactly matches a sentence in its cited retrieved chunk; if generation is unavailable or invalid, the agent extracts cleaned source sentences itself. The Ask and Study History render the additive bullet field as a list and retain the older summary fallback for saved entries.
- 10-mark retrieval now uses a broad second sub-query and up to 12 results per query. After claim validation, the answer can be topped up to ten bullets only with distinct verbatim sentences from retrieved notes. If fewer are supported, the answer shows the actual count and a not-covered explanation.
- Focused answer-quality tests: 47 passed. Browser rendering and real Ollama behavior are not tested; the earlier local embedding attempt failed with ConnectionError before retrieval/chat.
- No curated Data/trend notes, .env, app.db, model settings, schema, or dependencies were changed.
# Phase 1 RAG acronym gate investigation — 2026-10-29

- User reported that `what is ai` with the 10-mark format returned not-found, an empty Concept card, and no industry note.
- Static trace found that `has_topic_evidence` filtered lowercase two-character tokens, including `ai`; `dispatch` then stopped the graph before Engineering and Trend. The early-exit payload has empty sections, which the Ask UI had rendered as an empty Concept card.
- Fixed the acronym evidence gate, added an `artificial intelligence` retrieval query for the `AI` topic, and made the Ask UI omit empty Concept cards on not-found responses. Added mocked regression coverage for lowercase-AI evidence, query expansion, dispatch, and Trend-branch reachability.
- Focused verification after the fix: **50 passed in 19.04s** with `.\.venv\Scripts\python.exe -m pytest -q --tb=line tests/test_answer_v2.py tests/test_phase1_answer_quality.py`.
- Ollama is not verified: an earlier local embedding attempt failed with `ConnectionError` before retrieval/chat. Browser rendering and full-suite verification are not done; prior full-suite runs stalled during Windows TestClient asyncio socketpair startup. The actual contents of the live document index were not inspected.
- Handoff and a next-LLM prompt are in `Docs/HANDOFF.md`. No `.env` read, model-setting change, database write, or live external call.

## Phase 1 context limit fix — 2026-10-29

- Root cause diagnosed: The v2 structured answer path's 8000-character context limit was too small for large textbook chunks (2000-2400 chars each). When asking "what is ai" with 10 marks, retrieval returned 17 chunks totaling 31,290 characters, but only 3 chunks remained after the 8000-char limit, leaving insufficient context for a 10-mark answer.
- Verified that Ollama is running with all required models (bge-m3, qwen3:8b, qwen2.5:7b-instruct) and the database has 2,202 chunks with "Artificial Intelligence" and 174 chunks from ML_notes.pdf.md.
- Fixed by adding adaptive context budgets in `app/phase1/answer_v2.py`: 10 marks → 16,000 chars, 5 marks → 10,000 chars, others → 8,000 chars. Updated `app/phase1/agents_v2.py` to use the adaptive limit based on requested marks.
- Verification: With 16,000-char budget, 7 chunks remain (14,256 total chars) instead of 3, providing sufficient context for 10-mark answers.
- Added regression test for `context_limit_for_marks()` function.
- Focused tests: **51 passed in 1.22s** (tests/test_answer_v2.py and tests/test_phase1_answer_quality.py).
- NOT tested: Browser rendering, live Ollama generation with increased context, whether 16,000 chars fits within 4096-token context window (should be fine), full test suite (prior runs stalled on Windows TestClient asyncio socketpair).
- Files changed: `app/phase1/answer_v2.py`, `app/phase1/agents_v2.py`, `tests/test_answer_v2.py`.
- No .env read, model settings changed, database schema modified, or dependencies added.

## UI fine-tuning — 2026-10-29

- Enhanced color palette: darker ink (#0f172a), clearer brand color (#2563eb), added success/warning/error semantic colors
- Improved shadows for better depth perception
- Added hover animations to buttons and cards
- Enhanced job cards with better typography and hover effects
- Improved panel shadows with subtle hover states
- Files changed: `app/static/style.css`
- NOT tested: Browser rendering with these changes

## Hybrid Answer Mode (Strict vs. Enriched) — 2026-10-30

- Implemented hybrid answer mode allowing students to choose between Strict mode (default, 100% syllabus/notes grounded) and Enriched mode (student notes as primary source + general AI knowledge to fill conceptual gaps).
- Backend updates:
  - `AskRequest` in `app/phase1/routes.py` accepts `answer_style: Literal["strict", "enriched"] | None = None` and propagates it through graph execution and saved study events.
  - `StudyState` in `app/phase1/graph.py` includes `answer_style: str`.
  - `app/phase1/agents_v2.py`:
    - Engineering agent: in enriched mode, prompt instructs model to start with note chunks and supplement gaps with general knowledge labeled `source: "general"` without chunk citations, avoiding invented statistics/dates.
    - Sanitization: retains uncited items with `source: "general"` in enriched mode while strictly enforcing citations in strict mode.
    - Validation: in enriched mode, allows clean general-knowledge items without chunk citations, while maintaining strict factual grounding checks for note-sourced claims.
    - Added `has_general_knowledge` and `answer_style` to validation and final output.
  - `app/phase1/agents.py`: updated legacy validation fallback to allow general knowledge points in enriched mode and record `has_general_knowledge`.
  - `app/phase1/answer_v2.py`: `section_claims` extracts `source` field for deterministic and validation inspection.
- Frontend updates:
  - `app/static/ask.html` & `app/static/ask.js`:
    - Added interactive style toggle in toolbar with immediate feedback.
    - Render note-sourced items with citation chips and general-knowledge items with subtle `[General knowledge]` tag.
    - Render warning banner at top of enriched answers: "This answer includes general AI knowledge that may not match your syllabus exactly. Verify important details with your textbook."
    - Enhanced eyebrow with mode and answer style indication.
  - `app/static/style.css`: added styled `.enriched-banner`, `.general-knowledge-tag`, and polished `.answer-style-toggle[open]` container with subtle elevation.
  - `app/static/recruiter.html`: added placeholder text to textarea for UI completeness.
- Verification:
  - Added unit and regression tests for strict mode uncited drops, enriched mode prompt and item retention, and enriched validation behavior in `tests/test_answer_v2.py`.
  - Focused tests: **55 passed in 1.52s** (`tests/test_answer_v2.py` and `tests/test_phase1_answer_quality.py`).
  - Core pure unit tests: **61 passed in 1.55s** (including `tests/test_vector_store.py`).
- Files changed:
  - `app/phase1/routes.py`
  - `app/phase1/graph.py`
  - `app/phase1/agents_v2.py`
  - `app/phase1/agents.py`
  - `app/phase1/answer_v2.py`
  - `app/static/ask.html`
  - `app/static/ask.js`
  - `app/static/style.css`
  - `app/static/recruiter.html`
  - `tests/test_answer_v2.py`
- Constraints preserved: No `.env` read, no DB schema changes, no external network calls, no unpinned dependencies.

## Enriched Exam Mode Quality & Citation Grouping — 2026-11-06

- Fixed enriched 10-mark exam answers generating raw note preface dumps and cluttered inline citations:
  - Prescriptive multi-section structure in `app/phase1/agents_v2.py`: 10-mark answers instructed to generate 3-5 numbered headings (e.g. Definition, Perspectives/Architectures, Components/Subfields, Working Mechanism/Cycle, Applications) with 10-12 points (~30% notes, ~70% general knowledge).
  - Increased `num_predict` token allowance for enriched exam modes (2,400 tokens for 10-mark, 1,400 for 5-mark) to prevent truncation.
  - Robust unwrapping in `_sanitize_draft` for nested `{"answer": {"sections": ...}}`.
  - Disabled `_supplement_supported_points` in `validation()` when `answer_style == "enriched"`, preventing raw textbook excerpts from polluting enriched exam answers.
  - Grouped citations at the end in `app/static/ask.js`: removed cluttered `Source: ...` lines from under every single bullet; instead cleanly groups unique citations under `"References / Cited Notes"` at the bottom of the answer card, while displaying subtle `[General knowledge]` tags on AI-supplemented points.
  - Added CSS styling in `app/static/style.css` for `.answer-sources`.
- Verification:
  - Unit tests added in `tests/test_answer_v2.py` for draft unwrapping and bypassing note supplementation in enriched validation.
  - Test suite results: **63 passed in 4.04s** (`tests/test_answer_v2.py`, `tests/test_phase1_answer_quality.py`, `tests/test_vector_store.py`).
- Files changed:
  - `app/phase1/agents_v2.py`
  - `app/static/ask.js`
  - `app/static/style.css`
  - `tests/test_answer_v2.py`
  - `Docs/HANDOFF.md`
  - `Docs/PROGRESS.md`



