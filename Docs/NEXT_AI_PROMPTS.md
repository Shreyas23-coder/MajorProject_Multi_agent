# NEXT AI: setup steps and prompts

Use this when you give the project to Antigravity (or Codex, Claude Code or another coding AI). Keep this file for yourself. You do not need to put it in the project.

**Rule: one prompt per fresh session.** Do not mix the three tasks.

---

## Part A. Setup steps (do these once, in order)

**1. Make a safe copy.** Git does NOT protect `app.db` or `.env` (they are in `.gitignore`), so copy them by hand. In PowerShell:

```
cd C:\Users\NISHANTH\Projects\MyProject
git status
git add -A
git commit -m "snapshot before AI handoff"
mkdir ..\MyProject_backup
copy app.db ..\MyProject_backup\
copy .env ..\MyProject_backup\
```

Keep the backup folder out of OneDrive or any cloud sync, because `.env` holds your keys.

**2. Put the new files in place.**

```
move AGENTS.md Docs\AGENTS_codex_original.md
```

Then save these files:

| File | Where |
|---|---|
| new `AGENTS.md` | project root (next to `README.md`) |
| `06_ANSWER_QUALITY_SPEC.md` | `Docs\` |
| `07_UI_REDESIGN_SPEC.md` | `Docs\` |
| `answering_style_profile.md` | `Docs\` |
| your `handoff.md` (rename it) | `Docs\HANDOFF.md` |
| `04b_PHASE2_ENHANCEMENTS_BACKLOG.md` (your latest job-matching update) | `Docs\` |

**Do NOT put `NEXT_AI_PROMPTS.md` (this file) inside `Docs\`.** The AI reads every file in `Docs\`, and this file holds prompts for later sessions. Keep it outside the project, for example on your Desktop.

**Do not overwrite `Docs\01` to `Docs\05`.** Codex already adjusted them to match your code (SQLite vector store, `Data\` folders). My earlier copies still say ChromaDB and lowercase folders, so replacing them would make the next AI think your project is different from what it is.

**3. Add the update to the end of `Docs\HANDOFF.md`** (copy from Part C below).

**4. Commit the docs:**

```
git add -A
git commit -m "add docs 06, 07, style profile and new AGENTS.md"
```

**5. Open the project folder in the new IDE and start a NEW session for each prompt.** Run Prompt 1, read its report, then Prompt 2, then Prompt 3.

**6. After every session:** ask the AI to update `Docs/HANDOFF.md` (use Part D), test it yourself, then commit. Merge a branch only after you have tried it.

**If an AI goes out of scope:** run `git status` and `git diff` to see what changed. To undo one file, use `git restore <file>`. To abandon a whole task branch, use `git checkout main`. Your `app.db` backup is in `..\MyProject_backup`.

---

## Part B. The three prompts

### Prompt 1: Orientation and audit (read-only)

```
Objective: Learn my existing project and report its true state. Make NO changes.

Context (carry forward):
- Project: VTU Learning and Career Hub at C:\Users\NISHANTH\Projects\MyProject. A previous AI (Codex) built it; its tokens ran out and you are taking over.
- Locked stack: Python 3.12, FastAPI, plain HTML/CSS/JS in app/static (no Node), SQLite (chunks and embeddings stored in SQLite, ChromaDB intentionally NOT used), Ollama with qwen2.5:7b-instruct (chat) and bge-m3 (embeddings), LangGraph.
- Today: questions are answered with page citations and Ollama works. I am not satisfied with the answer quality or the UI.
- I am a beginner. Explain simply and give exact Windows PowerShell commands.
- Read first, in this order: AGENTS.md, README.md, Docs/HANDOFF.md, Docs/01 to Docs/07, Docs/answering_style_profile.md, Docs/AGENTS_codex_original.md. Report any file you could not find.
- Docs/04b_PHASE2_ENHANCEMENTS_BACKLOG.md is a wishlist, not a description of the code. Summarize what it adds in 3 lines, but do NOT treat differences between it and the code as errors.

Target state: one implementation-plan artifact (a report) with:
1. A 10-line summary of the project in your own words.
2. Verified state: which pages exist in app/static; whether tests exist and whether any test could write to app.db (grep first). If none can, run pytest and report pass/fail counts. If any might, STOP and ask me. For .env report only "set" or "not set" for ADZUNA keys, never the values.
3. A table of mismatches between docs and code (docs say / code does / recommend "update docs" or "change code").
4. For each agent in app/phase1/agents.py: one line on what it does today and whether its input and output can be traced.
5. The current context-window and model settings, reported only (do not change them).
6. A proposed order of work: answer quality v2 (Docs/06), then UI redesign (Docs/07), each as its own session.

Scope: READ-ONLY. Do NOT modify, create or delete any file. Do NOT run the web server. Do NOT install anything. Do NOT touch Data/engineering, Data/trend, app.db, .env, or the Ollama settings in app/config.py and app/llm.py.

Stop and ask me if: a command could write to app.db, a file you need is missing, docs and code conflict in a way that affects the plan, or an error is not understood after 2 attempts.

Progress: after each step output "✅ [what you completed]". Do not claim anything works unless you ran it and saw the result; write "not tested" otherwise. End with the report and wait for my approval.
```

🎯 Target: Antigravity (also works in Codex or Claude Code) · 💡 Orients the new AI in read-only mode, produces a plan artifact first, and surfaces doc-vs-code conflicts before anything changes.

---

### Prompt 2: Answer quality v2

```
Objective: Make study answers exam-ready, clearly structured and still fully grounded, by implementing Docs/06_ANSWER_QUALITY_SPEC.md behind a feature flag.

Starting state: Phase 1 works and cites pages, but answers are thin, citations are glued to sentences, comparison questions are answered as short bullets, and sources are unsorted. Follow AGENTS.md and Docs/06 exactly.

Target state:
- Stage A (new files only, existing behavior untouched): scripts/trace_question.py (read-only per-agent trace that does not write to app.db), Data/QuestionBank/answer_eval.csv (extend the existing 20 retrieval questions with expected mode and a few off-syllabus questions), scripts/evaluate_answers.py, and a baseline run of the CURRENT pipeline written to Docs/QUALITY_REPORT.md.
- Stage B: implement the v2 pipeline from Docs/06 section 4 behind config flag ANSWER_V2 (default OFF): planner modes/sub-queries, retrieval merge with neighbor chunks, structured Engineering output with chunk-id citations, Pedagogy rewrite of text fields only, deterministic plus claim-level Validation, citation rules, and INDUSTRY_FALLBACK = off. Add only new response fields; keep every existing field.
- Stage C: run the evaluation for v1 and v2 and add the comparison to Docs/QUALITY_REPORT.md, including latency.

Scope: only app/phase1/*, config flag handling, the new scripts, the new CSV and Docs/QUALITY_REPORT.md. Work on git branch answer-v2.
Do NOT touch: Data/engineering, Data/trend, app.db, .env, Ollama/model settings in app/config.py and app/llm.py, requirements*.lock, app/phase2/*, the front end.

Constraints:
- Do not train or fine-tune any model. Do not add ChromaDB or any dependency (follow Docs/05 if you believe one is unavoidable, and ask first).
- All LLM calls go through app/llm.py.
- Code decides layout, validation and numbers; the LLM only writes wording.
- If the current context window is too small for the merged chunks, report it and propose options. Do not change it.

Acceptance criteria: the proposed targets in Docs/06 section 9 are measured and reported honestly (pass or fail with numbers); existing pytest tests still pass; the answer for "Difference between LAN and WAN" in compare mode returns a table with cited rows and sorted, deduplicated sources.

Stop and ask me before: moving from one stage to the next, deleting any file, adding a dependency, changing the database schema, changing model settings, running anything that writes to app.db, or when an error is not resolved in 2 attempts.

Progress: start with an implementation-plan artifact and wait for my approval. After each stage output "✅ [what you completed]", the files changed, the commands to verify, what you actually ran with results, and what is not tested.
```

🎯 Target: Antigravity · 💡 One deliverable with approval gates between stages, behind a flag so the working pipeline can always be restored.

---

### Prompt 3: UI redesign

```
Objective: Redesign the front end so it looks modern and consistent, using plain HTML, CSS and JavaScript, as specified in Docs/07_UI_REDESIGN_SPEC.md.

Starting state: The UI in app/static works but looks basic: the top navigation wraps on a narrower window, the Recruiter link is shown to students, the home page is sparse, and the Ask page shows answers as a plain list. Follow AGENTS.md and Docs/07 exactly. The answer layout must match Docs/06 (answer modes, comparison table, citation chips, source drawer).

Target state: shared design tokens and components, a responsive layout shell with role-based navigation, and redesigned pages in the work order from Docs/07 section 9 (home first, then Ask, Assessments, Profile, Jobs and Paste a JD, Recruiter and login).

Scope: only files under app/static/. Work on git branch ui-redesign. Keep existing page filenames, routes, API routes and JSON field names. Keep existing element IDs or update the JavaScript in the same change.
Do NOT touch: any Python file, app.db, .env, Data/, Ollama settings, requirements*.lock.

Constraints:
- No TypeScript, no framework, no npm, no CDN, no external fonts. Use the system font stack. If a chart or editor library is needed, vendor an exact version locally and follow Docs/05; ask me first.
- Never use innerHTML with model output or user text. Use textContent or DOM builders.
- If a page needs a backend change, stop and ask. Do not make it.

Acceptance criteria: after each page, verify with the browser tool at 375px, 768px and 1440px: navigation never wraps, no horizontal page scroll, no console errors, keyboard focus is visible. Then smoke test as a student (log in, ask, open a source chip, start and submit an assessment, open profile, run a job search, paste a JD) and as a recruiter. Run the existing pytest suite. Save screenshots and report what you could not test.

Stop and ask me before: moving to the next page, adding a vendored library, deleting a file, touching anything outside app/static/, or when an error is not resolved in 2 attempts.

Progress: start with an implementation-plan artifact and wait for my approval. After each page output "✅ [what you completed]", files changed, and the verification results.
```

🎯 Target: Antigravity · 💡 Uses its browser verification at set widths, one page per approval, and forbids any backend or build-tool change.

> This prompt is for an agentic tool with real system access. Review the scope locks, forbidden actions and stop conditions before pasting. Confirm file paths, directories and permissions match the actual project.

---

## Part C. Add this to the end of `Docs/HANDOFF.md`

```
## 10. Update after handoff (written by the owner)
- Current focus: (1) answer quality, see Docs/06; (2) UI redesign, see Docs/07.
- Known answer problems: citations glued to sentences; comparison questions answered as short bullets; generic exam tips; unsorted sources; the industry section may use a general-knowledge fallback (owner decision pending).
- Known UI problems: navigation wraps on narrow windows; Recruiter link visible to students; sparse home page.
- Backlog (do not start unless asked): real question bank, coding problems, exam configuration import, Phase 2 enhancements (13 skills, company tiers), described in Docs/04b_PHASE2_ENHANCEMENTS_BACKLOG.md.
- app.db and .env are NOT protected by git. Backups are in ..\MyProject_backup.
- Workflow: one deliverable per session, on a git branch, plan first, stop for approval.
```

## Part D. Paste at the end of every session

```
Before we stop: update Docs/HANDOFF.md (section 7 Status and section 10) and Docs/PROGRESS.md with what you changed, what you actually tested with results, what is not done, and the next step. Change nothing else. Then show me the git status.
```
