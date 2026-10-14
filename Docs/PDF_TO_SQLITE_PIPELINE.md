# PDF → Markdown → SQLite Pipeline (Beginner Guide + LLM Context)

> **How to use this file:** Paste it into any LLM (Claude, ChatGPT, Gemini) and say:
> "Read this. Guide me step by step through the pipeline. I am a beginner. Ask me for output after every step."

---

## 1. Instructions for the LLM reading this

- The user is a **beginner** (college student, 3rd/4th year engineering). Explain every new term in one simple line the first time it appears.
- Go **one step at a time**. Give one command or one script, ask the user to run it, and ask them to paste the output or error before moving on.
- Do **not** dump all steps at once.
- The user is on **Windows 11** (PowerShell). Give Windows commands.
- Ask before assuming. If a result looks wrong (garbled text, missing pages), stop and debug first.
- Never invent file names or library functions. If unsure of an API, say so and suggest checking the library docs.

## 2. Project context (short)

The user is building a **local, anti-hallucination study assistant for VTU engineering students**.

- Student asks a question → system answers **only from the user's own VTU notes, syllabus and textbooks**, with citations (subject, module, page).
- Stack: **Ollama** (local Qwen and embedding models), **SQLite** (application database and local document store), **LangGraph** (agent flow), and **FastAPI**.
- Agents: Planner, Engineering (answers from notes), Trend (industry examples from local files), Pedagogy (formats answer), Validation (checks claims against retrieved chunks).
- **This file covers only the data pipeline**: turning the user's PDFs and industry Markdown into searchable chunks stored in SQLite.

### User hardware
- Laptop: ASUS ROG Strix G16, AMD Ryzen 9 8940HX, **16 GB RAM**, **NVIDIA RTX 5050 Laptop GPU 8 GB VRAM**, Windows 11.
- LLM planned: `qwen3:8b` via Ollama. Embeddings: `bge-m3` or `nomic-embed-text` via Ollama.

### User data
- PDFs of VTU notes, syllabus and textbooks.
- They are **typed/digital PDFs (text can be selected). Not scanned.** So **no OCR needed**.

## 3. Concepts explained simply

| Term | Simple meaning |
|---|---|
| **PDF** | A "print layout" file. Good for reading, bad for computers to understand structure. |
| **Markdown (.md)** | Plain text with simple marks: `# Heading`, `- bullet`. Computers and LLMs read it easily. |
| **Conversion** | Extracting text from the PDF and saving it as .md. |
| **Cleanup** | Removing junk from converted text: repeated page headers/footers, page numbers, broken lines. |
| **Chunk** | A small piece of text (about one paragraph or section). The LLM cannot read a whole textbook, so we search for the best few chunks. |
| **Embedding** | A list of numbers that represents the *meaning* of a chunk. Similar meaning → similar numbers. Made by an embedding model. |
| **SQLite document store** | A local database file that stores text chunks, metadata, and embedding numbers. Python ranks matching embeddings by cosine similarity. |
| **Metadata** | Labels stored with each chunk: subject, module, page, file. Used for filtering and citations. |
| **Manifest (YAML)** | One small file listing every PDF and its labels (subject, code, semester, module, type). Think of it as an **index card for each file**. |
| **YAML** | A simple text format for settings: `key: value`, with indentation for lists. |
| **RAG** | Retrieve the best chunks first, then ask the LLM to answer using only those chunks. |

## 4. Folder structure

```
project/
├─ Data/
│  ├─ engineering/       ← original PDFs. NEVER edit.
│  ├─ Markdown/          ← converted .md files, preserving subfolders
│  ├─ trend/             ← curated industry Markdown. NEVER edit during ingestion.
│  └─ manifest.yaml      ← subject/module labels for converted engineering files
├─ app.db                ← created automatically; contains app records and document chunks
└─ scripts/
   ├─ 00_init_db.py      create the local SQLite tables
   ├─ 01_convert.py      PDF → Markdown (+ cleanup)
   ├─ 02_ingest.py       Markdown → chunks → Ollama embeddings → SQLite
   └─ 03_ingest_trend.py industry Markdown → chunks → embeddings → SQLite
```

There is no separate vector database to install. The SQLite table `document_chunks` stores each chunk's text, embedding, source, and metadata. Rows use the logical collection names `vtu_notes`, `vtu_syllabus`, and `industry_trends`. Python's standard-library cosine scan finds the nearest chunks. It scans matching rows, so record query speed after the full dataset is ingested.

## 5. Setup (Windows PowerShell)

Use the hash-locked installation steps in `05_SECURE_INSTALL_PROTOCOL.md`; do not install with an unpinned `pip install` command. The project environment is `.venv`. Confirm Ollama has the embedding model with `ollama list`.

## 6. Step A: Convert PDF → Markdown (with cleanup)

`scripts/01_convert.py`

```python
import re, pathlib, collections
import pymupdf4llm

RAW = pathlib.Path("data/raw_pdfs")
OUT = pathlib.Path("data/markdown")
OUT.mkdir(parents=True, exist_ok=True)

def find_repeated_lines(pages, threshold=0.3):
    """Lines that appear on >30% of pages are headers/footers. Remove them."""
    counter = collections.Counter()
    for text in pages:
        for line in set(l.strip() for l in text.splitlines() if l.strip()):
            counter[line] += 1
    limit = max(3, int(len(pages) * threshold))
    return {line for line, n in counter.items() if n >= limit}

def clean_page(text, junk):
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s in junk:
            continue
        if re.fullmatch(r"(page\s*)?\d{1,4}", s, flags=re.I):  # lone page numbers
            continue
        lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()

for pdf in RAW.rglob("*.pdf"):
    chunks = pymupdf4llm.to_markdown(str(pdf), page_chunks=True)
    texts = [c["text"] for c in chunks]
    junk = find_repeated_lines(texts)
    parts = []
    for i, text in enumerate(texts, start=1):          # i = page number
        parts.append(f"\n<!-- page:{i} -->\n{clean_page(text, junk)}")
    out_file = OUT / (pdf.stem + ".md")
    out_file.write_text("".join(parts), encoding="utf-8")
    print(f"OK  {pdf.name} -> {out_file.name}  ({len(texts)} pages, {len(junk)} junk lines removed)")
```

**Manual check (mandatory):** open 3–4 of the .md files. Look for:
1. Text in correct reading order.
2. Headings marked with `#`.
3. Tables not completely destroyed.
4. Leftover repeated header/footer text. If found, add a regex for it in `clean_page`.

Do not hand-edit hundreds of files. Fix the script instead and re-run.

## 7. Step B: Manifest (the index cards)

`data/manifest.yaml`: one entry per .md file (file name = PDF name without `.pdf`, plus `.md`).

```yaml
- file: CN_module1_notes.md
  subject: Computer Networks
  code: 21CS52
  semester: 5
  module: 1
  type: notes          # notes | textbook | syllabus

- file: CN_syllabus.md
  subject: Computer Networks
  code: 21CS52
  semester: 5
  module: 0            # 0 = whole subject
  type: syllabus
```

Rules: use the exact same spelling of a subject everywhere. The `type` decides which collection the file goes into.

## 8. Step C: Ingest chunks and embeddings into SQLite

The scripts create logical collections inside the `document_chunks` table: `vtu_notes` (notes + textbooks), `vtu_syllabus` (syllabus), and `industry_trends` (curated Trend Markdown). All three live in the same `app.db` file that Phase 2 uses.

From the project root, initialize the database and ingest the converted engineering Markdown:

```powershell
.\.venv\Scripts\python.exe scripts\00_init_db.py
.\.venv\Scripts\python.exe scripts\02_ingest.py
```

For each manifest entry, `scripts/02_ingest.py` splits the converted page text into roughly 2,400-character chunks with 300-character overlap. It asks Ollama's local `bge-m3` model for an embedding for each chunk, then stores the text, embedding, and citation metadata in SQLite. The script replaces that source file's old chunk rows only after all its new embeddings have been received, so a failed embedding call does not delete its prior rows.

Ingest the curated Trend Markdown separately:

```powershell
.\.venv\Scripts\python.exe scripts\03_ingest_trend.py
```

The Trend script reads `Data/trend` recursively and does not edit those source files. It reads standard YAML front matter or the simple leading `topic:` / `subjects:` metadata already used by the current corpus. If a file has no topic field, it uses the filename as a topic label. It splits by `##` headings and common plain-text section headings, embeds each chunk with Ollama, and stores metadata for filtering and citations.

## 9. Step D: Check retrieval BEFORE building any agent

Use the Phase 1 retrieval functions in `app/phase1/retrieval.py` to embed a question with Ollama and search SQLite. Returned rows include the chunk ID, text, metadata, and cosine distance. The `subject` and `module` filters are applied before ranking; if fewer than three notes match, note retrieval relaxes filters in the order defined in `03_PHASE1_SPEC.md`.

**Pass criteria:** write 20 real exam questions with the expected module. For at least 16 of 20, the correct chunk appears in the top 5. Record query latency too. If retrieval or speed misses the target, inspect the conversion, manifest, or chunk size before building the agents.

## 10. Common problems

| Problem | Fix |
|---|---|
| Garbled/merged words | Inspect the generated Markdown and adjust the converter for that PDF. |
| Tables broken | Accept for v1 and note which files have important tables. |
| Same answer from many chunks | Overlap may be too large or PDFs may be duplicates. Check the source files. |
| Wrong subject returned | Check manifest spelling and use the `subject` filter. |
| Slow ingestion | Embedding runs locally through Ollama. Batches of 32 are used. |
| Slow search | SQLite cosine search scans matching rows. Record latency and dataset size; consider an indexed vector package only if the prototype misses the demo's needs. |
| `ollama` connection error | Make sure Ollama is running and `bge-m3` appears in `ollama list`. |

## 11. Definition of done

- [ ] All PDFs converted and 3–4 generated Markdown files manually checked
- [ ] Manifest complete and every TODO replaced with confirmed metadata
- [ ] SQLite contains the three logical collections, with chunk counts printed per file
- [ ] 20-question retrieval and latency evaluation passes
- [ ] Re-running ingestion replaces a file's rows without creating duplicates
