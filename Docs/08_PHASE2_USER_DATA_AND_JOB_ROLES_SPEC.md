# 08 — PHASE 2 BACKEND: USER DATA, DATA MAP AND JOB ROLE SEARCH

> Read `AGENTS.md` first. This file adds to `Docs/04_PHASE2_SPEC.md` (what was built). It covers: the database decision, how each student's data is stored and protected, a data map the owner can inspect, and a new "What roles are you looking for?" job search option.
> Rules that always apply: code decides numbers, the LLM only explains, never read or print `.env`, follow `Docs/05_SECURE_INSTALL_PROTOCOL.md` for any dependency.

---

## 1. Decision record: the database stays SQLite

**Decision (October 2026): keep SQLite as the only database.** Do not migrate to MongoDB unless the owner approves a separate written plan.

| Reason | Detail |
|---|---|
| Nothing to install | SQLite is part of Python (the `sqlite3` module). The database is one file, `app.db` |
| The data is relational | users, attempts, answers, questions and scores link to each other by ids. SQL joins and constraints suit this |
| Phase 1 depends on it | document chunks and embeddings already live in the same file. Phase 1 works and is verified |
| Migration cost and risk | Auth, exams, grading, profile, jobs, recruiter and study history all use SQL. Moving them means rewriting most of the backend and its tests, adding a dependency (a MongoDB driver) that needs vetting under doc 05, and running a database server |
| Viewing the data | A SQLite viewer (section 4) gives the same "see everything" experience as MongoDB Compass |

**Revisit only if:** the owner's college requires MongoDB, or the app needs to store large amounts of unstructured documents. If so, the plan must keep embeddings in SQLite, put all database access behind one repository module, bind MongoDB to localhost with authentication enabled, and be approved before any work starts.

## 2. Per-user data rules (mandatory)

1. **Identity comes only from the server session.** Never accept `user_id`, `student_id` or similar from a request body, query string or form. Read the user from the signed session cookie.
2. Every query on student data (attempts, answers, code submissions, skill scores, snapshots, job preferences, match results, study events) is filtered by the session user's id.
3. A student can never read another student's attempt, review, profile or preferences. Return 403 or 404.
4. Recruiters see only students with `recruiter_visible = 1`, and only profile summaries (never raw answers).
5. Passwords are bcrypt hashes. The session cookie is `HttpOnly` and `SameSite=Lax`. `SESSION_SECRET` is not the default value. Report any of these that are not true.
6. Everything is saved at the moment it happens, so a restart or refresh loses nothing.

## 3. What is saved and where (verify against the real code)

This is the design from `Docs/04_PHASE2_SPEC.md`. The implemented code may differ in small ways, so the AI must verify it and write `Docs/DATA_MAP.md`.

| Event | Table(s) written |
|---|---|
| Student registers | `users`, `students` |
| Student starts an exam | `attempts`, `attempt_questions` (the frozen question paper) |
| Student clicks an option (autosave) | `answers` |
| Student runs or submits code | `code_submissions` |
| Student submits the exam | `answers.is_correct`, `attempts.status`, `skill_scores`, `profile_snapshots` |
| Student opens Find jobs | `jobs`, `job_cache`, `api_usage`, `match_results` |
| Student asks a study question | `study_events` |
| Student sets job role preferences (new) | `job_preferences` (section 6) |

### Required: `Docs/DATA_MAP.md`
Exact table and column names from the real schema, the file and function that writes each one, which column ties a row to a user, and read-only sample SQL the owner can paste into a viewer. Sample queries to adapt after verifying names:

```sql
SELECT id, usn, name, role FROM users;

SELECT a.id, u.usn, a.exam_id, a.status, a.started_at, a.submitted_at
FROM attempts a JOIN users u ON u.id = a.user_id ORDER BY a.id DESC;

SELECT question_id, chosen, is_correct FROM answers WHERE attempt_id = 1;

SELECT u.usn, s.skill, s.score, s.n, s.level
FROM skill_scores s JOIN users u ON u.id = s.user_id ORDER BY u.usn, s.skill;
```

## 4. How the owner views the database
- The file is `app.db` in the project root (about 115 MB, mostly document chunks and embeddings). There is no server and no connection string. A viewer opens the file directly.
- Recommended viewer: **DB Browser for SQLite**, installed only from its official website and checked under doc 05's approach for tools. Open the file with **Open Database Read Only**. A VS Code SQLite viewer extension is an alternative; check its publisher first.
- **Close the app first, or copy all `app.db*` files** (`app.db-wal` and `app.db-shm` can hold recent writes). Browse a copy, not the live file.
- Do not edit `document_chunks`. Embeddings are binary and not human-readable.
- Useful tables to browse: `users`, `attempts`, `answers`, `skill_scores`, `profile_snapshots`, `jobs`, `job_cache`, `match_results`, `study_events`.

## 5. Persistence and isolation verification (required before Phase 2 is called done)
Create `tests/test_user_persistence.py` (or a script) using FastAPI's test client with a **temporary database** (set `DB_PATH` to a temp file; never `app.db`). Mock all LLM and Adzuna calls.

1. Register two users, Appu and Bhavana. Log each in separately.
2. Each starts the same exam, answers with known choices, and submits.
3. Assert: every `answers` row belongs to the correct user's attempt; `is_correct` values match the answer key; `skill_scores` match hand-computed numbers; `profile_snapshots` exist.
4. Assert Appu cannot fetch Bhavana's attempt, review or profile (403/404), and that a `user_id` sent in a request body is ignored.
5. Assert a recruiter sees only students with `recruiter_visible = 1`, and no raw answers.
6. Close and re-open the database. Assert the data is still there and the profile is unchanged.
7. Assert the exam start response contains no correct answers or hidden tests.

## 6. Job search with roles ("What roles are you looking for?")

**Goal:** when a student clicks Find jobs, the backend uses the **current logged-in user's** skill profile, searches Adzuna, scores each job against that profile, and shows ranked results. The student can optionally say which roles to search for.

### 6.1 Behavior
- **Default (no preference saved):** unchanged. The backend picks the top 3 roles from the student's skills (doc 04, section 12.2).
- **With preferences:** the student chooses up to **3 roles** from the role templates (Frontend, Backend, Full Stack, Data Analyst, and so on), plus optional extra keywords (for example "react intern"), a **location** and a **level** (Internship or Fresher). The backend builds Adzuna searches from the chosen roles' `search_queries` plus the level, keywords and location.
- Scoring does not change. Every job is scored against the **session user's** `skill_scores` using the existing matcher, and grouped into Top matches and Stretch roles. The page shows a line such as "Searching for: Backend, Full Stack in Bengaluru, Fresher".
- If the student has fewer than 4 skills with data, show the existing friendly message and allow browsing unscored listings.

### 6.2 UI (Jobs page)
Next to **Refresh jobs**, add a **What roles are you looking for?** control: role chips (max 3), a keywords box, a location box and a level selector, with **Save and search**. A **Use my skills instead** option clears preferences. Keep current styling and banners (for example the sample-data banner) until the UI redesign.

### 6.3 API (all use the session user)
| Method | Path | Purpose |
|---|---|---|
| GET | `/jobs/preferences` | Return the saved preferences (or defaults) |
| PUT | `/jobs/preferences` | Save roles, keywords, location, level |
| POST | `/jobs/find` | Existing route. Uses the saved preferences, or optional fields in the body |

### 6.4 Storage (needs owner approval: it adds one table)
```sql
CREATE TABLE IF NOT EXISTS job_preferences (
  user_id INTEGER PRIMARY KEY REFERENCES users(id),
  roles_json TEXT NOT NULL DEFAULT '[]',
  keywords TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  level TEXT NOT NULL DEFAULT 'fresher',
  updated_at TEXT NOT NULL
);
```
Create it with `IF NOT EXISTS` in the schema setup. Do not alter or drop any existing table. Back up `app.db` first.

### 6.5 Adzuna handling
- Keys: `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` are in `.env`. **The owner creates the Adzuna account and types the keys. The AI never reads, prints or logs them.**
- Check: `scripts/check_adzuna.py` reads the keys from the environment, makes **one** request with a tiny page size, and prints only the HTTP status and the number of results, never the keys or the full URL.
- Verify parameter names against the official Adzuna developer documentation before coding.
- Cache key = query + location + level + day. Reuse cached results for 24 hours. Enforce `ADZUNA_DAILY_CAP`. At most 3 roles per click, so at most a few calls.
- Adzuna receives only search words and location, never user identity, names or scores.
- Without keys, or on an Adzuna error, show cached or sample data with a clear banner. Never crash.
- Keep the "Jobs by Adzuna" attribution.

## 7. Content the owner must provide (no code can replace this)
| Item | Current state | Needed |
|---|---|---|
| Question bank | Only an example file | A real `questions.csv`: at least 5 questions per skill to see scores (low confidence), 20 or more per skill for a good profile. Human-written, answer keys double-checked |
| Exams | Example configuration only | A real exam definition imported with `scripts/import_exams.py` |
| Coding problems | Folder empty | At least 2 problems with hidden tests and a reference solution |
| Adzuna keys | Not set | Owner registers and adds keys to `.env` |

Until the question bank exists, every profile shows "Not enough data". That is correct behavior, not a bug.

## 8. Acceptance criteria
1. `Docs/DATA_MAP.md` exists and matches the real database, with a working sample query for each table.
2. The persistence and isolation tests in section 5 pass.
3. With keys set, Find jobs uses the logged-in user's profile; a second click within the cache window makes no Adzuna call (check `api_usage`).
4. Saving role preferences changes the searches, the page shows what was searched, and preferences are per user.
5. With no keys, the page still works with clearly labeled sample data.
6. Existing `pytest` tests still pass, and new tests cover preferences, query building, and the one-user-cannot-read-another rule.
