# VTU Agentic Knowledge Engine and Career Matcher

A local-first study and career application for VTU engineering students. The project uses FastAPI, SQLite, Ollama, and plain HTML/CSS/JavaScript.

## Data and database

- `Data/engineering/` contains your original PDFs. The converter reads them and leaves them unchanged.
- `Data/Markdown/` contains the converted engineering notes, preserving the source file names.
- `Data/trend/` contains your curated industry Markdown. The importer reads these files without editing them.
- `Data/manifest.yaml` labels every converted file. It keeps printed legacy course codes when the source is older than the 2022 scheme; `MULTI-COURSE`, `UNMAPPED`, and semester/module `0` are explained in the file rather than guessed away.
- `app.db` is the only database. Its `document_chunks` table stores text chunks, metadata, and embedding vectors. Python's built-in `sqlite3` and cosine scoring handle retrieval; no second database or vector-store package is required.

The data flow is `PDF → Markdown → text chunks → bge-m3 embeddings → app.db`. SQLite is the only database; you do not need a separate database to convert PDFs or store chunks. `bge-m3` creates embeddings. The study assistant calls `qwen2.5:7b-instruct` through the local Ollama service for planning, grounded answers, industry summaries, and citation checks. No cloud LLM is used. The industry section prefers cited local Trend notes; when they do not support an answer, it can provide a short general-knowledge fallback clearly labeled as unverified by those notes.

## Current build status

- Environment: Python 3.12, hash-locked dependencies, package audit clean, and ChromaDB removed from the active environment.
- Engineering conversion: all 46 PDFs have matching Markdown files under `Data/Markdown/`. 44 files produced searchable chunks; the Big Data Analytics and Machine Learning textbook Markdown files had no usable extracted text. Their separate notes did index.
- Trend data: all 38 Markdown files were embedded with `bge-m3` and stored in `app.db`, including a source-backed LAN/WAN industry note.
- Phase 1: module-aware chunk indexing and the 20-question retrieval gate are complete; 20/20 expected files ranked in the top five (average 0.43 seconds per query). The authenticated `/ask` SSE endpoint and local study page are wired to Qwen, with note citations, local trend sources, validation, feedback, and study history.
- Phase 2 foundation: SQLite tables, student sign-in, server-side attempt APIs, deterministic scoring and matching, CSV/YAML importers, profile, job description, Adzuna, and recruiter pages are present.
- No human-reviewed Phase 2 question bank or coding problem files are present yet, and Adzuna search needs your own credentials in an ignored `.env` file.

## Run locally

Open PowerShell in `C:\Users\NISHANTH\Projects\MyProject`:

```powershell
ollama list
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Confirm that `qwen2.5:7b-instruct` and `bge-m3` appear in `ollama list`, then open `http://127.0.0.1:8000`, create a student account, and choose **Ask from my notes**. The API health endpoint is `http://127.0.0.1:8000/health`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

The app defaults to `OLLAMA_HOST=http://localhost:11434` and `OLLAMA_MODEL=qwen2.5:7b-instruct` in `app/config.py`. To change the model, set `OLLAMA_MODEL` in the ignored project `.env`; keep `EMBED_MODEL=bge-m3` unless the corpus is re-embedded too. A live Qwen sample answered a Computer Networks question, cited note pages, and passed the claim check. Review citations against the source when judging answer quality.

## Next data steps

1. Review a few answers and their citations in the study assistant.
2. Review the two text-empty textbook conversions if you want those books searchable.
3. Add human-written, reviewed Phase 2 questions to `Data/QuestionBank/questions.csv` and reviewed coding problems to `Data/CodingProblems/`. Each coding problem needs a reference solution that passes all listed cases; its importer executes that solution with the local trusted-demo runner.

## Automated checks

The `tests/` folder contains unit checks for SQLite vector helpers, scoring, role matching, and the prototype code runner. Run them with `.\.venv\Scripts\python.exe -m pytest` after opening PowerShell in the project folder. They have been added but were not run during this setup.

See `Docs/05_SECURE_INSTALL_PROTOCOL.md` before changing dependencies or adding Ollama models. The coding runner is a trusted-demo prototype, not a secure sandbox; do not expose it to untrusted users.
