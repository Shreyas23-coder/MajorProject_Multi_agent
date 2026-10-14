# 02 — ARCHITECTURE AND TECH STACK

> Read `01_PROJECT_CONTEXT.md` first. This file defines **what to use, where files go, how pieces connect, and the order to build them**.

---

## 1. System overview

```
                    ┌───────────────────────────────────────────┐
  Browser (HTML/JS) │ Login · Ask · Exam · Profile · Jobs · Recruiter │
                    └───────────────┬───────────────────────────┘
                                    │ HTTP / JSON (+ SSE for progress)
                    ┌───────────────▼───────────────────────────┐
                    │              FastAPI backend               │
                    │  auth · phase1 routes · phase2 routes      │
                    └──┬─────────────┬───────────────┬──────────┘
                       │             │               │
              ┌────────▼───┐   ┌─────▼──────┐  ┌─────▼───────────┐
              │ LangGraph  │   │  SQLite    │  │ Adzuna API      │
              │ (Phase 1)  │   │ one file   │  │ (external, only │
              └──┬─────┬───┘   └────────────┘  │  outside call)  │
                 │     │                       └─────────────────┘
        ┌────────────────────────────────────────────────────────────┐
        │ Ollama: Qwen (chat) + bge-m3 (embeddings)                  │
        └────────────────────────────────────────────────────────────┘
```

SQLite is the only database. Its `document_chunks` table stores Phase 1 text, metadata, and embeddings beside Phase 2 application records. Python's standard library ranks matching rows by cosine similarity; there is no separate vector database or database package. Phase 1 and Phase 2 share login, SQLite, the Ollama wrapper, and the UI shell. They connect at two points:
- Phase 2 weak topics → "Study this topic" button → pre-fills a Phase 1 question.
- Phase 2 gap roadmap items link to Phase 1 questions.

## 2. Tech stack (chosen for beginner-friendliness)

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.11 or 3.12** | Supported by the approved project libraries on Windows |
| Backend | **FastAPI + Uvicorn** | Simple, automatic API docs at `/docs`, easy for AI assistants to generate |
| Frontend | **Plain HTML + CSS + JavaScript** served by FastAPI from `app/static/` | No Node, no build step, one server to run |
| Code editor in browser | Plain local textarea in the current prototype | No additional browser package; Monaco can be added later with a pinned, integrity-checked local asset |
| Charts | Canvas drawing in local JavaScript | No external chart package |
| Database and document store | **SQLite** via Python's built-in `sqlite3` | Zero setup, one file; stores app records and Phase 1 chunks/metadata/embeddings |
| Vector search | Python standard-library cosine scan over SQLite rows | No added package or service; query time grows with the number of candidate chunks |
| LLM runtime | **Ollama** | Easy local models |
| Chat model | `qwen2.5:7b-instruct` default; `qwen3:8b` optional comparison | Both are already installed locally; follow `05_SECURE_INSTALL_PROTOCOL.md` before adding another model |
| Embeddings | `bge-m3` via Ollama | Good multilingual-quality retrieval, small |
| Agent flow | **LangGraph** | Parallel nodes, shared state, retry loops |
| PDF conversion | `pymupdf4llm` | Typed PDFs to markdown |
| Chunking | `langchain-text-splitters` | Reliable splitter |
| Auth | Session cookie (Starlette `SessionMiddleware`) + `bcrypt` password hashes | Minimal and standard |
| HTTP client | `httpx` | Calls Adzuna |
| Config | `python-dotenv`, `pyyaml` | `.env` for secrets, YAML for templates |
| Tests | `pytest` | Test scoring and matching |
| Code runner | Python `subprocess` with timeout | No Docker needed for prototype |

### Dependency files

`requirements.in` lists the approved runtime packages. `requirements-dev.in` adds the reviewed development tools. Install only from `requirements.lock` or `requirements-dev.lock` with hashes enforced, following `05_SECURE_INSTALL_PROTOCOL.md`.

### Setup commands (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --require-hashes --only-binary :all: -r requirements-dev.lock
ollama list        # confirm qwen2.5:7b-instruct and bge-m3 are present
python -m uvicorn app.main:app --reload
```

## 3. Folder layout

```
vtu-career-ai/
├─ Docs/                      ← project specs, security protocol, and pipeline guide
├─ CLAUDE.md / AGENTS.md      ← 5-line pointer: "read docs/01..04 first" (name depends on the coding tool)
├─ .env.example
├─ requirements.in / requirements.lock
├─ requirements-dev.in / requirements-dev.lock
├─ app/
│  ├─ main.py                 ← creates FastAPI app, mounts static, includes routers
│  ├─ config.py               ← reads .env
│  ├─ db.py                   ← sqlite3 connection helper + init_db()
│  ├─ auth.py                 ← register/login/logout, role checks
│  ├─ llm.py                  ← ONE wrapper for all Ollama calls (see section 5)
│  ├─ phase1/
│  │   ├─ retrieval.py        ← SQLite cosine queries
│  │   ├─ agents.py           ← planner, engineering, trend, pedagogy, validation functions
│  │   ├─ graph.py            ← LangGraph wiring
│  │   └─ routes.py           ← /ask, /feedback, /progress
│  ├─ phase2/
│  │   ├─ exam.py             ← start, autosave, submit
│  │   ├─ grading.py          ← MCQ grading + skill score math (pure functions)
│  │   ├─ runner.py           ← Python code runner
│  │   ├─ profile.py          ← build profile JSON, levels, confidence
│  │   ├─ roles.py            ← load role templates + synonyms, fit calculation
│  │   ├─ jobs.py             ← Adzuna client, cache, rate counter
│  │   ├─ matcher.py          ← job scoring, grouping, gaps
│  │   ├─ jd.py               ← paste-JD analysis
│  │   ├─ recruiter.py        ← candidate filter and ranking
│  │   └─ routes.py
│  └─ static/                 ← index.html, login.html, ask.html, exam.html, profile.html,
│                               jobs.html, paste_jd.html, progress.html, recruiter.html, app.js, style.css
├─ Data/
│  ├─ engineering/            ← original PDFs (never edit)
│  ├─ Markdown/               ← converted notes
│  ├─ trend/                  ← Trend agent markdown files
│  ├─ manifest.yaml           ← metadata for every notes file
│  ├─ QuestionBank/           ← questions.csv and retrieval evaluation
│  ├─ CodingProblems/         ← CP001.yaml, CP002.yaml …
│  └─ Config/
│      ├─ role_templates.yaml
│      └─ skill_synonyms.yaml
├─ app.db                     ← SQLite file for app records and document chunks (auto-created)
├─ scripts/
│  ├─ 01_convert.py           ← PDF → markdown (see PDF_TO_SQLITE_PIPELINE.md)
│  ├─ 02_ingest.py            ← markdown → chunks + embeddings → SQLite
│  ├─ evaluate_retrieval.py   ← 20 reviewed queries → M1 top-five report
│  ├─ import_questions.py     ← CSV → SQLite, with validation report
│  ├─ import_coding.py        ← YAML problems → SQLite
│  ├─ import_exams.py         ← exam definitions → SQLite
│  └─ 03_ingest_trend.py      ← Data/trend → chunks + embeddings → SQLite
└─ tests/                     ← test_grading.py, test_roles.py, test_matcher.py, test_runner.py
```

## 4. Configuration (`.env.example`)

```
OLLAMA_MODEL=qwen2.5:7b-instruct
EMBED_MODEL=bge-m3
OLLAMA_HOST=http://localhost:11434
DB_PATH=app.db
SESSION_SECRET=change-me
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
ADZUNA_DAILY_CAP=200
JOB_CACHE_HOURS=24
```

## 5. LLM wrapper rules (`app/llm.py`)

All Ollama calls go through one module so behavior is consistent.

- `chat(messages, temperature=0.2, json_mode=False, think=False, timeout=120)`
- JSON outputs: request JSON format, parse with `json.loads`, retry once on failure, then return a safe fallback. Never crash the request on bad JSON.
- Turn **thinking off** for formatting-type agents. Optionally on for Validation if latency is acceptable. Verify the `think` parameter against the installed `ollama` package version.
- Use `temperature` 0 to 0.3 everywhere. This system favors consistency over creativity.
- Keep `num_ctx` at 4096–8192. More context uses more VRAM and may push the model off the GPU.
- Embeddings: `embed(texts: list[str]) -> list[list[float]]`, batch size 32.
- Log latency per call to the console during development.

## 6. Authentication and roles

- Table `users` with role `student | recruiter | admin`.
- Login by **USN (roll number) or email + password**. Hash with bcrypt. Session cookie.
- Dependency helpers: `require_login`, `require_role("recruiter")`.
- Create the admin and a recruiter account via `scripts/seed_demo.py`. Students self-register.
- This is prototype-grade auth. State that honestly.

## 7. Build milestones (do in this order; each has a "done when")

| # | Milestone | Done when |
|---|---|---|
| **M0** | Setup: repo, venv, requirements, Ollama models, `/health` endpoint, SQLite init | `uvicorn` runs; `ollama ps` shows model on GPU; `/health` returns ok |
| **M1** | Data: convert PDFs, complete manifest, ingest chunks and embeddings into SQLite, retrieval test (see `03`) | At least 16 of 20 test questions return the right chunk in top 5; record query latency because cosine ranking scans stored rows |
| **M2** | Engineering agent in terminal with citations and NOT_FOUND behavior | Off-syllabus question returns "Not found in your notes"; every bullet cites |
| **M3** | Trend corpus (first 20 files), ingest, Trend agent | Known topic returns industry section with sources; unknown topic returns "no industry note yet" |
| **M4** | Pedagogy + Validation + LangGraph + `/ask` with SSE progress events | End-to-end answer in the final format; injected false claim is removed |
| **M5** | Auth, DB tables, chat page, progress tracking | Register, login, ask, see history |
| **M6** | Question bank import, MCQ exam engine, grading, `skill_scores`, profile page with radar | Take a sample exam; profile shows correct scores and levels |
| **M7** | Coding round (Monaco + runner + hidden tests + AI review) | 2 sample problems graded correctly, including a timeout case |
| **M8** | Role templates, synonyms, matcher, paste-JD page | Pasted JD returns fit %, strengths, gaps, roadmap |
| **M9** | Adzuna client, cache, rate counter, "Find relevant jobs" button | Click returns ranked list; second click uses cache (no API call) |
| **M10** | Recruiter view, consent switch, `seed_demo.py`, README, demo script | Recruiter ranks seeded candidates against a pasted JD |

## 8. Four-day plan (honest, tight)

The data is ready, but two kinds of work take real time: **content** (question bank, industry notes, role weights) and **debugging retrieval quality**. Start content immediately, in parallel with code.

| Day | Code | Content (in parallel) |
|---|---|---|
| **1** | M0, M1, M2 | Draft 20 industry files; write the first 60 MCQs |
| **2** | M3, M4, M5 | Finish industry files; MCQs to ~150; 4 coding problems with tests |
| **3** | M6, M7 | Review all answer keys; finalize role templates and synonyms |
| **4** | M8, M9, M10, demo rehearsal | Seed demo data; write README and demo script |

**Cut list if time runs short (in this order):** recruiter view → Greenhouse/Lever → post-exam chat → coding AI review (keep test cases) → Validation retry loop (keep one validation pass). Never cut: citations, NOT_FOUND behavior, code-based grading, the paste-JD feature.

## 9. Non-functional requirements

- **Latency:** record end-to-end seconds for a Phase 1 answer on this laptop; tune model size, chunk count, or validation approach if it is too slow for a demo.
- **Reliability:** every LLM and API failure must show a friendly message, not a stack trace.
- **Privacy:** recruiter sees only students with `recruiter_visible = 1`. Passwords hashed. No student data leaves the laptop except job search keywords sent to Adzuna.
- **Reproducibility:** one command to initialize the DB, import data, and seed a demo.

## 10. Known risks

| Risk | Mitigation |
|---|---|
| Model too large for 8 GB VRAM → slow | Check `ollama ps`; drop to 4B; reduce `num_ctx` |
| Poor PDF conversion → bad retrieval | Manual check of converted files; retrieval test gate in M1 |
| LLM-written industry notes contain errors | Human review; Sources section required; `last_reviewed` date |
| Wrong answer key in the question bank | Import validator + manual double check |
| Student code runs on the host machine | Timeout, banned-import scan, temp dir; trusted testers only; Docker if opened up |
| Adzuna limits (25/min, 250/day, 2,500/month default) and truncated descriptions | Cache, daily cap counter, paste-JD for precise analysis |
| Adzuna terms for commercial use | Prototype is fine; re-read the terms before any public launch |
