# 01 — PROJECT CONTEXT
## VTU Agentic Knowledge Engine and Career Matcher

> **Paste this file first into any LLM or coding agent.** It explains what is being built and why, the decisions already made, and the rules the AI must follow while helping.
> Companion files: `02_ARCHITECTURE_AND_TECH_STACK.md`, `03_PHASE1_SPEC.md`, `04_PHASE2_SPEC.md`.
> Optional supporting file for Phase 1 data prep: `PDF_TO_SQLITE_PIPELINE.md`.

---

## 1. One-paragraph summary

A **local-first web application for VTU engineering students** (Visvesvaraya Technological University, India). It has two phases that share one backend, one database and one login:

- **Phase 1 — Dual-Track RAG study assistant.** The student asks a question. The system answers **only from the builder's own VTU notes, syllabus and textbooks** (chunks and embeddings stored in SQLite), with citations. It also shows a second section: **how that topic is used in industry**, from a local, curated set of industry notes. Goal: learn for exams and projects in parallel, **without hallucination**.
- **Phase 2 — Assessment and Career Match.** Students take sections-based online exams (aptitude, JavaScript, DBMS, backend, cloud, AI and so on). **Code grades the exam.** A skill profile is built and stored in SQLite. The system then **recommends live entry-level jobs and internships ranked by fit** (Adzuna API), shows **missing skills**, and lets a student **paste any job description** to see fit and a learning roadmap. Recruiters can browse opted-in candidates and rank them against a job description.

## 2. The problem being solved

1. LLM chatbots hallucinate and do not know a student's real syllabus. Answers must be **grounded in the student's own material, with citations**.
2. Students study theory but do not see **industry usage**. Each answer should connect the concept to the real world.
3. Students do not know **which jobs fit them** or **what to learn next**. Job postings use different words ("problem solving", "REST") than syllabus subjects ("DSA", "Networks"). The system bridges that gap with role templates.

## 3. Users

| User | What they do |
|---|---|
| **Student** | Asks study questions, takes exams, sees skill profile, finds matching jobs, pastes job descriptions for fit analysis |
| **Recruiter** | Filters opted-in candidates by skills, pastes a job description to rank candidates |
| **Builder/Admin** | Loads notes, question bank, industry notes, role templates (the project owner) |

## 4. Core principles (do not violate)

1. **Code decides numbers. The LLM explains.** Grading, skill scores, levels, match percentages and rankings are plain deterministic Python. The LLM only writes explanations, summaries and roadmaps from numbers that code already computed.
2. **Grounded or silent.** If the notes do not contain the answer, reply "Not found in your notes". Never guess.
3. **Local first.** Ollama and the shared SQLite database run on the builder's laptop. SQLite stores both application records and Phase 1 document chunks/embeddings; the only external call is the job API.
4. **Simple beats clever.** Prefer plain Python functions, one frontend approach and no extra frameworks. The builder is a beginner, and the project must stay explainable in a college demo.
5. **No answer keys in the browser.** The server holds correct answers and test cases. The client never receives them before submission.
6. **Exam questions are human-written.** The LLM never creates exam questions or answer keys, and the RAG is not used for exams.

## 5. Builder profile and hardware

- Final-year engineering student, **beginner** to this stack. College project, but it must work reliably end to end.
- Target: working demo in about **4 days**, because the notes and textbook data are already prepared as typed (not scanned) PDFs.
- Laptop: ASUS ROG Strix G16, AMD Ryzen 9 8940HX, **16 GB RAM (about 15 GB usable)**, **NVIDIA RTX 5050 Laptop GPU with 8 GB VRAM**, Windows 11 Home. Free disk about 670 GB.
- Consequence: one 8B-class model at a time, context 4k–8k, no parallel heavy LLM jobs.

## 6. Scope

**In scope (v1)**
- Phase 1: RAG over VTU notes, syllabus-aligned answers, industry section from local files, validation, citations, simple study-progress tracking.
- Phase 2: exam engine (MCQ + Python coding round), skill profile with radar chart, role-template matching, Adzuna job search with cache, paste-JD analysis, recruiter view with student consent, post-exam explanation chat.

**Out of scope (future work, say so honestly in the demo)**
- Web search toggle for the Trend agent (Phase 1 industry section is local files only).
- Direct LinkedIn scraping (against their terms; use job APIs instead).
- Proctoring or anti-cheating, mobile apps, payments, multi-college deployment.
- LLM tool-calling agents that call APIs by themselves.
- React coding questions run live (React is tested with MCQs only in v1).

## 7. Locked decisions

| Topic | Decision |
|---|---|
| LLM | Qwen via Ollama. Use installed `qwen2.5:7b-instruct` by default; compare with installed `qwen3:8b` if needed. Do not add another model without following `05_SECURE_INSTALL_PROTOCOL.md`. |
| Embeddings | `bge-m3` via Ollama |
| Vector search | SQLite `document_chunks` table plus local cosine ranking in Python's standard library |
| Agent flow | LangGraph: Planner → (Engineering ∥ Trend) → Pedagogy → Validation (retry max 2) |
| Trend agent | Local curated markdown files only. No web search in v1 |
| Database | SQLite |
| Backend / Frontend | FastAPI; plain HTML/CSS/JS pages served by FastAPI (no React build step) |
| MCQ grading | Code compares to a stored answer key. No LLM |
| Question bank | Human-written, human-reviewed, imported from CSV |
| Coding round | Python-only in v1; run against hidden test cases; score = 80% tests + 20% Qwen review |
| Skills tracked | DSA, DBMS, OS, Networks, Aptitude, JavaScript, React, Backend, Cloud, AI, Coding |
| Levels | strong ≥ 70, intermediate 40–69, beginner < 40 |
| Job API | Adzuna (country `in`) as primary; Greenhouse/Lever public boards optional for full job text; Jooble optional |
| Matching | Role templates with weights + synonym dictionary + deterministic formula |
| Job refresh | On button click, with 24 h cache in SQLite |
| Recruiter view | Only students who opt in (consent flag) |
| Charts/analysis | Python + Chart.js. **No MATLAB** |

## 8. Glossary (for a beginner)

- **RAG:** retrieve the most relevant text chunks first, then make the LLM answer using only those chunks.
- **Chunk:** a small piece of a document, roughly a section.
- **Embedding:** numbers representing a chunk's meaning, used for similarity search.
- **SQLite vector search:** chunks and embeddings are stored in the local SQLite file; Python ranks candidate vectors by cosine similarity.
- **Agent (here):** a Python function that calls the LLM with a specific job and returns structured output.
- **LangGraph:** a library that wires agent functions into a flow with shared state and loops.
- **Role template:** a YAML entry with skill weights for a job role (for example Backend: DSA 0.20, DBMS 0.20…).
- **Fit / match %:** how well a student's skill scores satisfy a role's weights, computed by code.
- **Gap:** a skill that matters for a job but where the student scores low.

## 9. Rules for the AI assistant helping build this (IMPORTANT)

1. **Read all four docs before writing code.** First reply with a 10-line summary and any questions. Do not write code yet.
2. **Work one milestone at a time** (see the milestone list in `02_ARCHITECTURE_AND_TECH_STACK.md`). Finish it, show how to run it, and wait for the builder to confirm before the next one.
3. **Explain in beginner terms.** Say what each file does. Give exact Windows PowerShell commands.
4. **No new frameworks** beyond the stack in file 02 without asking. No React/Node build tooling, no ORMs, no Docker unless the builder asks.
5. **Never let the LLM compute scores or grade.** Write scoring and matching as pure functions with `pytest` tests.
6. **Never send answer keys or hidden test cases to the browser.**
7. **Do not invent APIs.** For Adzuna, Ollama and LangGraph, check the installed version's docs or real error messages, and say when something is unverified. SQLite uses Python's built-in `sqlite3` module.
8. **Keep secrets out of code.** Use `.env` (and provide `.env.example`).
9. **Small, readable code.** Short functions, type hints, comments only where non-obvious.
10. **After each milestone:** list files created or changed, how to run and test, and what to commit to git.
11. **If something in these docs is ambiguous or wrong, ask. Do not silently choose.**

### Kickoff prompt to paste with these files

> Read the four documents (01 to 04) completely. Do not write code yet. Reply with: (1) a 10-line summary of the project in your own words, (2) any contradictions or missing details you found, (3) the exact steps for Milestone M0 on Windows 11. Then wait for my approval.

### Prompt for each later milestone

> Implement Milestone **M#** exactly as specified in docs 02, 03 and 04. Follow the rules in doc 01 section 9. When done, tell me which files you created, the commands to run it, how to verify it works, and what to commit.

## 10. Document map

| File | Contents |
|---|---|
| `01_PROJECT_CONTEXT.md` | This file: vision, principles, decisions, AI rules |
| `02_ARCHITECTURE_AND_TECH_STACK.md` | Stack, folder layout, config, shared database, build milestones, 4-day plan |
| `03_PHASE1_SPEC.md` | RAG data, LangGraph agents, output format, validation, progress tracking |
| `04_PHASE2_SPEC.md` | Exams, scoring, profile, job matching, recruiter view, schema, tests |
