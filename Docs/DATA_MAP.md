# VTU Compass data map

This map is based on the schema in **app/db.py** and the current write queries in the application and import scripts. I did not open or inspect **app.db**. The source default is a project-root **app.db**; **app/config.py** can override that path from the process environment. I did not inspect **.env**, so the active database path is not verified.

The signed session identifies the current user by **users.id**. Exam selections are saved in **answers**. Each answer row has no **user_id** column: its **attempt_id** points to **attempts.id**, and that attempt's **user_id** identifies the student. **app/phase2/exam.py:save_answer()** writes the selected option immediately; **submit_attempt()** later fills **is_correct**.

## Tables, columns, writers, and user link

Column names below are the exact names created by the current **init_db()** schema, including the **available_on** column added by migration 5.

| Table | Exact columns | Current writer(s) | User link |
|---|---|---|---|
| schema_migrations | version, applied_at | app/db.py:init_db() inserts migration versions 1–5 | None; database-wide bookkeeping |
| document_chunks | collection, chunk_id, source_file, document, embedding, embedding_dimension, metadata_json | app/phase1/vector_store.py:replace_source_chunks(); called by the Phase 1 ingestion scripts | None; shared VTU and industry documents |
| users | id, usn, name, email, password_hash, role, created_at | app/auth.py:register() for students; scripts/create_recruiter.py:main() for recruiters; scripts/seed_demo.py:_ensure_account() for synthetic demo users | id is the identity referenced by user-owned rows and the session |
| students | user_id, semester, branch, recruiter_visible | app/auth.py:register() inserts; app/phase2/routes.py:set_recruiter_visibility() updates; scripts/seed_demo.py:_ensure_account() adds demo profiles | Direct: user_id |
| questions | id, skill, topic, difficulty, question, option_a, option_b, option_c, option_d, correct, explanation, active | scripts/import_questions.py:main(); scripts/seed_demo.py:_ensure_demo_question_and_exam() adds one synthetic demo question; scripts/seed_exhibition_exams.py:main() uses the importer | None; shared question bank |
| coding_problems | id, title, statement, starter_code, function_name, difficulty, topic | scripts/import_coding.py:main() | None; shared coding bank |
| test_cases | id, problem_id, input_json, expected_json, hidden | scripts/import_coding.py:main() | None; shared cases, linked to coding_problems.id |
| exams | id, title, semester, duration_min, sections_json, active, available_on | scripts/import_exams.py:main(); scripts/seed_demo.py:_ensure_demo_question_and_exam() adds a synthetic demo exam; also called through scripts/seed_exhibition_exams.py:main() | None; shared exam definitions |
| attempts | id, user_id, exam_id, started_at, deadline_at, submitted_at, status | app/phase2/exam.py:start_attempt() | Direct: user_id |
| attempt_questions | attempt_id, question_id, position | app/phase2/exam.py:start_attempt() | Indirect: attempt_id → attempts.user_id |
| answers | attempt_id, question_id, chosen, is_correct, answered_at | app/phase2/exam.py:save_answer() inserts/updates; submit_attempt() grades by updating is_correct | Indirect: attempt_id → attempts.user_id. **This is where exam answers are stored.** |
| attempt_problems | attempt_id, problem_id, position | app/phase2/exam.py:start_attempt() | Indirect: attempt_id → attempts.user_id |
| code_submissions | id, attempt_id, problem_id, code, passed, total, ai_review_json, score, submitted_at | app/phase2/routes.py:submit_code() | Indirect: attempt_id → attempts.user_id |
| skill_scores | user_id, skill, score, n, confidence, level, updated_at | app/phase2/profile.py:recompute_profile(); scripts/seed_demo.py:_ensure_account() inserts synthetic scores only when absent | Direct: user_id |
| profile_snapshots | id, user_id, attempt_id, profile_json, created_at | app/phase2/profile.py:recompute_profile() | Direct: user_id; attempt_id records which submission caused the snapshot |
| study_events | id, user_id, ts, query, subject, module, topic, confidence, validation_passed, helpful, final_json | app/phase1/routes.py:_save_event() inserts; feedback() updates helpful | Direct: user_id |
| jobs | id, source, external_id, title, company, location, snippet, url, posted_at, role_guess, skill_hits_json, fetched_at | app/phase2/jobs.py:_fetch_query() stores normalized JSearch listings; scripts/seed_demo.py:_ensure_sample_jobs() inserts labeled synthetic examples | None; shared listing cache. JSearch inserts do not populate role_guess or skill_hits_json |
| job_cache | cache_key, response_json, fetched_at | app/phase2/jobs.py:_fetch_query(); scripts/seed_demo.py:_ensure_sample_jobs() stores a separate local sample bundle | None; shared response cache |
| api_usage | day, provider, calls | app/phase2/jobs.py:_finish_api_call() records a request after its response or confirmed post-connect failure | None; shared daily provider counter; JSearch monthly usage is summed from these daily rows |
| api_usage_reservations | reservation_id, day, provider, reserved_at | app/phase2/jobs.py:_reserve_api_call() inserts a temporary quota reservation; _finish_api_call() removes it | None; shared short-lived request reservation, not user-owned data |
| match_results | user_id, job_id, fit, matched_json, missing_json, grp, computed_at | app/phase2/jobs.py:find_jobs() | Direct: user_id |
| job_preferences | user_id, roles_json, keywords, location, level, updated_at | app/phase2/routes.py:write_job_preferences() inserts/updates and clears; app/phase2/jobs.py:get_job_preferences() reads | Direct: user_id, which is the session user's users.id |

**Exam answers** are stored in **answers**. The answers table has no user_id; join answers.attempt_id to attempts.id, then use attempts.user_id. **Job search preferences** are stored per student in **job_preferences**, keyed by the authenticated session user's id; GET and PUT requests do not accept a user identity from the client.

## Read-only SQL examples

Open the configured SQLite file in read-only mode in DB Browser for SQLite. Paste and run **one SELECT statement at a time**. These examples do not modify data. The example for answers joins through the owning attempt so the student's name and USN are visible.

~~~sql
-- schema_migrations
SELECT version, applied_at FROM schema_migrations ORDER BY version;

-- document_chunks (omits the binary embedding for readability)
SELECT collection, chunk_id, source_file, document, embedding_dimension, metadata_json
FROM document_chunks LIMIT 20;

-- users (intentionally omits password_hash)
SELECT id, usn, name, email, role, created_at FROM users ORDER BY id;

-- students
SELECT u.name, u.usn, s.user_id, s.semester, s.branch, s.recruiter_visible
FROM students AS s JOIN users AS u ON u.id = s.user_id ORDER BY s.user_id;

-- questions
SELECT id, skill, topic, difficulty, question, option_a, option_b, option_c, option_d,
       correct, explanation, active
FROM questions ORDER BY id LIMIT 20;

-- coding_problems
SELECT id, title, statement, starter_code, function_name, difficulty, topic
FROM coding_problems ORDER BY id;

-- test_cases
SELECT id, problem_id, input_json, expected_json, hidden
FROM test_cases ORDER BY problem_id, id;

-- exams
SELECT id, title, semester, duration_min, sections_json, active, available_on
FROM exams ORDER BY id;

-- attempts
SELECT at.id, u.name, u.usn, at.user_id, at.exam_id, at.started_at, at.deadline_at,
       at.submitted_at, at.status
FROM attempts AS at JOIN users AS u ON u.id = at.user_id
ORDER BY at.id DESC;

-- attempt_questions
SELECT at.user_id, aq.attempt_id, aq.question_id, aq.position
FROM attempt_questions AS aq JOIN attempts AS at ON at.id = aq.attempt_id
ORDER BY aq.attempt_id, aq.position;

-- answers: exam answer storage and owning student
SELECT u.name, u.usn, at.user_id, a.attempt_id, at.exam_id, a.question_id,
       a.chosen, a.is_correct, a.answered_at
FROM answers AS a
JOIN attempts AS at ON at.id = a.attempt_id
JOIN users AS u ON u.id = at.user_id
ORDER BY a.attempt_id DESC, a.question_id;

-- attempt_problems
SELECT at.user_id, ap.attempt_id, ap.problem_id, ap.position
FROM attempt_problems AS ap JOIN attempts AS at ON at.id = ap.attempt_id
ORDER BY ap.attempt_id, ap.position;

-- code_submissions
SELECT u.name, u.usn, at.user_id, cs.id, cs.attempt_id, cs.problem_id,
       cs.code, cs.passed, cs.total, cs.ai_review_json, cs.score, cs.submitted_at
FROM code_submissions AS cs
JOIN attempts AS at ON at.id = cs.attempt_id
JOIN users AS u ON u.id = at.user_id
ORDER BY cs.id DESC;

-- skill_scores
SELECT u.name, u.usn, ss.user_id, ss.skill, ss.score, ss.n, ss.confidence, ss.level, ss.updated_at
FROM skill_scores AS ss JOIN users AS u ON u.id = ss.user_id
ORDER BY u.name, ss.skill;

-- profile_snapshots
SELECT u.name, u.usn, ps.id, ps.user_id, ps.attempt_id, ps.profile_json, ps.created_at
FROM profile_snapshots AS ps JOIN users AS u ON u.id = ps.user_id
ORDER BY ps.id DESC;

-- study_events
SELECT u.name, u.usn, se.id, se.user_id, se.ts, se.query, se.subject, se.module,
       se.topic, se.confidence, se.validation_passed, se.helpful, se.final_json
FROM study_events AS se JOIN users AS u ON u.id = se.user_id
ORDER BY se.id DESC;

-- jobs (shared listings)
SELECT id, source, external_id, title, company, location, snippet, url, posted_at,
       role_guess, skill_hits_json, fetched_at
FROM jobs ORDER BY id DESC LIMIT 20;

-- job_cache (response may contain a large JSON payload)
SELECT cache_key, substr(response_json, 1, 500) AS response_preview, fetched_at
FROM job_cache ORDER BY fetched_at DESC LIMIT 20;

-- api_usage
SELECT day, provider, calls FROM api_usage ORDER BY day DESC, provider;

-- api_usage_reservations (normally contains only requests currently in flight)
SELECT reservation_id, day, provider, reserved_at
FROM api_usage_reservations ORDER BY reserved_at DESC;

-- match_results
SELECT u.name, u.usn, mr.user_id, mr.job_id, mr.fit, mr.matched_json,
       mr.missing_json, mr.grp, mr.computed_at
FROM match_results AS mr JOIN users AS u ON u.id = mr.user_id
ORDER BY mr.computed_at DESC;

-- job_preferences (saved search settings for each user)
SELECT u.name, u.usn, p.user_id, p.roles_json, p.keywords, p.location, p.level, p.updated_at
FROM job_preferences AS p JOIN users AS u ON u.id = p.user_id
ORDER BY p.updated_at DESC;
~~~
