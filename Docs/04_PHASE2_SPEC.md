# 04 — PHASE 2 SPEC: Assessment, Skill Profile and Career Match

> Read `01_PROJECT_CONTEXT.md` and `02_ARCHITECTURE_AND_TECH_STACK.md` first.
> **Golden rule: code decides numbers. The LLM only explains.**

---

## 1. Goal

1. Students take **section-based online exams**. MCQs are graded by code against a stored answer key. A Python coding round is graded by hidden test cases.
2. Results become a **skill profile** (score, level, confidence per skill) stored in SQLite and shown as a radar chart.
3. A button **"Find relevant jobs"** reads the profile, picks the best-fit roles, fetches live entry-level jobs from Adzuna, scores each job against the profile, and shows a ranked list with **matched and missing skills**.
4. A **Paste a Job Description** page returns fit %, strengths, gaps and a learning roadmap for any job.
5. **Recruiters** can filter opted-in candidates by skills and rank them against a pasted job description.

## 2. Skills tracked

`DSA, DBMS, OS, Networks, Aptitude, JavaScript, React, Backend, Cloud, AI, Coding`

- **Coding** = the Python coding round (test cases + AI review).
- **Backend** = MCQs on backend development (REST, HTTP status codes, authentication, caching, Node/Express concepts, API design).
- **React** = MCQs only in v1.
- Every other skill = MCQs.

**Levels (code, not LLM):** `strong ≥ 70`, `intermediate 40–69`, `beginner < 40`, or `not enough data`.

## 3. Question bank (human-written, no AI generation)

Stored in `Data/QuestionBank/questions.csv` and imported by `scripts/import_questions.py`.

| Column | Rules |
|---|---|
| `id` | Unique, for example `DBMS-017` |
| `skill` | One of the 11 skills above (the exam section) |
| `topic` | Free text, for example `normalization`, `deadlock`, `closures` |
| `difficulty` | `easy`, `medium` or `hard` |
| `question` | Text. Code snippets allowed (markdown fences) |
| `option_a` … `option_d` | Exactly four options |
| `correct` | `A`, `B`, `C` or `D` |
| `explanation` | 1–3 lines. Shown after the exam and used by the explanation chat |

**Import validator must report:** duplicate ids, missing fields, `correct` not in A–D, empty options, unknown skill, and question counts per skill and difficulty. **A wrong answer key is the worst bug in this module, so the builder double-checks every key.**

Target for the prototype: about 20–30 questions per skill. Do not copy questions from commercial assessment sites.

## 4. Coding problems

One YAML file per problem in `Data/CodingProblems/`:

```yaml
id: CP001
title: Two Sum
language: python
function_name: two_sum
difficulty: medium
topic: arrays
statement: |
  Given a list of integers and a target, return the indices of the two numbers that add up to target.
starter_code: |
  def two_sum(nums, target):
      pass
reference_solution: |
  def two_sum(nums, target):
      seen = {}
      for index, value in enumerate(nums):
          complement = target - value
          if complement in seen:
              return [seen[complement], index]
          seen[value] = index
      return []
tests:
  - {input: [[2, 7, 11, 15], 9], expected: [0, 1], hidden: false}
  - {input: [[3, 2, 4], 6], expected: [1, 2], hidden: false}
  - {input: [[3, 3], 6], expected: [0, 1], hidden: true}
  - {input: [[1, 5, 8, 3], 11], expected: [2, 3], hidden: true}
```

Rules: inputs are JSON argument lists; outputs are compared by JSON equality. **Every problem needs a reference solution that passes all visible and hidden tests** before it goes in the bank. `scripts/import_coding.py` executes that solution with the local prototype runner, so import only trusted files you created or reviewed; the runner is not a security sandbox.

## 5. Exam design

Exams are rows in `exams`. `sections_json` defines sections, for example:

```json
[
  {"type": "mcq", "skill": "Aptitude", "count": 15},
  {"type": "mcq", "skill": "JavaScript", "count": 10},
  {"type": "mcq", "skill": "DBMS", "count": 10},
  {"type": "mcq", "skill": "Backend", "count": 10},
  {"type": "mcq", "skill": "Cloud", "count": 5},
  {"type": "mcq", "skill": "AI", "count": 5},
  {"type": "coding", "problems": ["CP001", "CP002"]}
]
```

### Exam engine rules
1. **Start:** creating an attempt picks questions per section (random from the bank, balanced across difficulty where possible) and **freezes the paper** in `attempt_questions`, so a refresh shows the same questions.
2. The API returns questions and options **only**. Never `correct`, `explanation` or hidden tests.
3. **Autosave:** every click calls `POST /attempts/{id}/answer`. A refresh restores the state.
4. **Timer is server-side:** `deadline_at = started_at + duration`. Answers after the deadline are rejected. The browser timer is cosmetic.
5. **Submit** (or auto-submit at the deadline): the server grades, writes `answers.is_correct`, recomputes `skill_scores`, and saves a `profile_snapshots` row.
6. **After submit** the student can open the review page: correct answers and explanations. Before submit this endpoint returns 403.
7. UI: section tabs, question palette showing answered/unanswered, a countdown, a confirm-submit dialog. Anti-cheating and proctoring are out of scope.

## 6. Coding round

**Flow:** the student sees the statement, visible examples and a Monaco editor with `starter_code`. **Run** executes visible tests only. **Submit** executes all tests (visible and hidden) and stores the result.

**Runner (`runner.py`):**

```python
HARNESS = """
import json, sys
from solution import {fn}
args = json.loads(sys.stdin.read())
print(json.dumps({fn}(*args)))
"""
# For each test: write solution.py + harness.py into a temp dir, run
# [sys.executable, "harness.py"] with the JSON args on stdin,
# timeout = 2 seconds, capture stdout (cap ~10 KB), compare JSON to expected.
```

**Safety (prototype-grade, state this honestly):**
- Reject code containing banned tokens before running: `import os`, `import sys`, `subprocess`, `socket`, `shutil`, `open(`, `__import__`, `eval(`, `exec(`, `requests`, `urllib`. This is a speed bump, not real isolation.
- Temp directory per run, timeout, output cap. Trusted testers only. If opened to strangers, move the runner into Docker with no network.

**Score per problem:** `0.8 × (tests_passed / total_tests) + 0.2 × (ai_review / 100)`.

**AI review (Qwen, temperature 0, only if at least one test passed):**
```json
{"readability": 0-10, "approach": 0-10, "comments": ["short feedback", "..."]}
```
`ai_review = (readability + approach) × 5`. The review is **feedback plus a small score component**; correctness comes from the tests.

**Coding skill score** = difficulty-weighted average of problem scores × 100 (easy 1, medium 2, hard 3).

## 7. Scoring (pure functions in `grading.py`, with pytest tests)

**MCQ skill score**

```
weight(easy)=1, weight(medium)=2, weight(hard)=3
skill_score = 100 × Σ(weight × is_correct) / Σ(weight)      # over all questions shown for that skill
```
- Unanswered questions count as wrong.
- Aggregate across **all submitted attempts** by the student. Keep a per-attempt snapshot so progress over time can be shown.

**Confidence by number of questions n (for a skill)**

| n | confidence |
|---|---|
| < 5 | `not enough data` (score stored as NULL) |
| 5–9 | low |
| 10–19 | medium |
| ≥ 20 | high |

For Coding: n < 2 problems → not enough data; 2–3 → low; ≥ 4 → medium.

**Level:** from the thresholds in section 2.

## 8. Profile JSON (what the LLM sees, and what matching uses)

The numbers live in SQLite. The LLM receives only this compact object, never raw answer history.

```json
{
  "user_id": 12, "semester": 5, "as_of": "2026-10-08",
  "skills": {
    "DSA":        {"score": 72, "level": "strong",       "n": 15, "confidence": "medium"},
    "DBMS":       {"score": 55, "level": "intermediate", "n": 10, "confidence": "medium"},
    "Networks":   {"score": 30, "level": "beginner",     "n": 6,  "confidence": "low"},
    "JavaScript": {"score": 50, "level": "intermediate", "n": 10, "confidence": "medium"},
    "Backend":    {"score": 40, "level": "intermediate", "n": 10, "confidence": "medium"},
    "Coding":     {"score": 80, "level": "strong",       "n": 2,  "confidence": "low"},
    "Cloud":      {"score": null, "level": "not enough data", "n": 2, "confidence": "none"}
  },
  "weak_topics": ["deadlock", "normalization", "TCP"],
  "strong_topics": ["graphs", "SQL joins"],
  "trend": {"DSA": "+8", "DBMS": "+3"}
}
```

- `weak_topics` / `strong_topics`: per-topic accuracy from `answers` joined with `questions.topic` (at least 3 questions in the topic; bottom/top 3).
- **Profile narrative (Qwen):** 5 lines max, written only from this JSON, never claiming strength where `confidence` is low or `not enough data`.

## 9. SQLite schema (Phase 2)

```sql
CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  usn TEXT UNIQUE, name TEXT, email TEXT UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('student','recruiter','admin')),
  created_at TEXT NOT NULL
);
CREATE TABLE students (
  user_id INTEGER PRIMARY KEY REFERENCES users(id),
  semester INTEGER, branch TEXT,
  recruiter_visible INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE questions (
  id TEXT PRIMARY KEY, skill TEXT NOT NULL, topic TEXT, difficulty TEXT NOT NULL,
  question TEXT NOT NULL,
  option_a TEXT NOT NULL, option_b TEXT NOT NULL, option_c TEXT NOT NULL, option_d TEXT NOT NULL,
  correct TEXT NOT NULL CHECK (correct IN ('A','B','C','D')),
  explanation TEXT, active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE coding_problems (
  id TEXT PRIMARY KEY, title TEXT, statement TEXT, starter_code TEXT,
  function_name TEXT, difficulty TEXT, topic TEXT
);
CREATE TABLE test_cases (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  problem_id TEXT NOT NULL REFERENCES coding_problems(id),
  input_json TEXT NOT NULL, expected_json TEXT NOT NULL, hidden INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE exams (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, semester INTEGER,
  duration_min INTEGER NOT NULL, sections_json TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id), exam_id INTEGER NOT NULL REFERENCES exams(id),
  started_at TEXT NOT NULL, deadline_at TEXT NOT NULL, submitted_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('in_progress','submitted','expired'))
);
CREATE TABLE attempt_questions (
  attempt_id INTEGER NOT NULL REFERENCES attempts(id),
  question_id TEXT NOT NULL REFERENCES questions(id),
  position INTEGER NOT NULL,
  PRIMARY KEY (attempt_id, question_id)
);
CREATE TABLE answers (
  attempt_id INTEGER NOT NULL, question_id TEXT NOT NULL,
  chosen TEXT, is_correct INTEGER, answered_at TEXT,
  PRIMARY KEY (attempt_id, question_id)
);
CREATE TABLE code_submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  attempt_id INTEGER NOT NULL, problem_id TEXT NOT NULL,
  code TEXT NOT NULL, passed INTEGER, total INTEGER,
  ai_review_json TEXT, score REAL, submitted_at TEXT
);
CREATE TABLE skill_scores (
  user_id INTEGER NOT NULL, skill TEXT NOT NULL,
  score REAL, n INTEGER NOT NULL, confidence TEXT, level TEXT, updated_at TEXT,
  PRIMARY KEY (user_id, skill)
);
CREATE TABLE profile_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  attempt_id INTEGER, profile_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL, external_id TEXT NOT NULL,
  title TEXT, company TEXT, location TEXT, snippet TEXT, url TEXT, posted_at TEXT,
  role_guess TEXT, skill_hits_json TEXT, fetched_at TEXT NOT NULL,
  UNIQUE (source, external_id)
);
CREATE TABLE job_cache (cache_key TEXT PRIMARY KEY, response_json TEXT NOT NULL, fetched_at TEXT NOT NULL);
CREATE TABLE api_usage (day TEXT NOT NULL, provider TEXT NOT NULL, calls INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, provider));
CREATE TABLE match_results (
  user_id INTEGER NOT NULL, job_id INTEGER NOT NULL,
  fit INTEGER, matched_json TEXT, missing_json TEXT, grp TEXT, computed_at TEXT,
  PRIMARY KEY (user_id, job_id)
);
```
(`study_events` for Phase 1 is defined in `03_PHASE1_SPEC.md`.)

## 10. Role templates (`Data/Config/role_templates.yaml`, starting version)

Weights in each role sum to **1.00**. Treat them as version 1: tune by counting skills in about 10 real fresher postings per role and testing with made-up profiles.

```yaml
target_score: 60          # a skill score at or above this counts as "good enough" (ratio capped at 1.0)
roles:
  - role: Backend Developer
    weights: {DSA: 0.20, DBMS: 0.20, JavaScript: 0.20, Backend: 0.15, Coding: 0.10, Networks: 0.05, OS: 0.05, Aptitude: 0.05}
    search_queries: ["backend developer fresher", "node.js developer fresher"]
    title_keywords: ["backend", "back end", "node", "api developer"]
  - role: Frontend Developer
    weights: {JavaScript: 0.30, React: 0.25, Coding: 0.10, DSA: 0.10, Aptitude: 0.10, Networks: 0.10, DBMS: 0.05}
    search_queries: ["frontend developer fresher", "react developer fresher"]
    title_keywords: ["frontend", "front end", "react", "ui developer"]
  - role: Full Stack Developer
    weights: {JavaScript: 0.20, React: 0.15, Backend: 0.15, DBMS: 0.15, DSA: 0.15, Coding: 0.10, Networks: 0.05, Aptitude: 0.05}
    search_queries: ["full stack developer fresher", "mern developer fresher"]
    title_keywords: ["full stack", "fullstack", "mern", "web developer"]
  - role: Software Engineer
    weights: {DSA: 0.30, Coding: 0.20, Aptitude: 0.15, DBMS: 0.10, OS: 0.10, Networks: 0.05, JavaScript: 0.05, Backend: 0.05}
    search_queries: ["software engineer fresher", "sde intern"]
    title_keywords: ["software engineer", "sde", "software developer", "associate engineer"]
  - role: Data Analyst
    weights: {DBMS: 0.35, Aptitude: 0.25, Coding: 0.15, AI: 0.15, DSA: 0.10}
    search_queries: ["data analyst fresher", "sql analyst intern"]
    title_keywords: ["data analyst", "business analyst", "sql developer", "bi analyst"]
  - role: Cloud / DevOps Engineer
    weights: {Cloud: 0.30, Networks: 0.20, OS: 0.20, Coding: 0.15, Backend: 0.10, DBMS: 0.05}
    search_queries: ["cloud engineer fresher", "devops intern"]
    title_keywords: ["cloud", "devops", "sre", "site reliability", "infrastructure"]
  - role: ML / AI Engineer
    weights: {AI: 0.35, Coding: 0.20, DSA: 0.15, Aptitude: 0.10, DBMS: 0.10, Cloud: 0.10}
    search_queries: ["machine learning engineer fresher", "ai engineer intern"]
    title_keywords: ["machine learning", "ml engineer", "ai engineer", "data scientist", "nlp"]
  - role: QA / Test Engineer
    weights: {Aptitude: 0.25, Coding: 0.20, DBMS: 0.15, JavaScript: 0.15, Backend: 0.10, Networks: 0.05, OS: 0.05, DSA: 0.05}
    search_queries: ["qa engineer fresher", "test engineer intern"]
    title_keywords: ["qa", "quality assurance", "test engineer", "sdet", "tester"]
```
Add more roles later (up to about 15). A unit test must assert every role's weights sum to 1.00.

## 11. Skill synonyms (`Data/Config/skill_synonyms.yaml`, starting version)

Job postings rarely say "DSA" or "Networks". These phrases map posting language to your skills. Matching: lowercase text, whole-word/phrase regex, avoid very short tokens.

```yaml
DSA:        ["data structures", "algorithms", "problem solving", "problem-solving", "competitive programming", "coding rounds"]
Aptitude:   ["logical reasoning", "analytical", "quantitative", "logical thinking", "problem solving", "problem-solving"]
DBMS:       ["sql", "mysql", "postgresql", "postgres", "database", "nosql", "mongodb", "rdbms"]
OS:         ["linux", "unix", "operating system", "multithreading", "shell scripting"]
Networks:   ["tcp", "http", "dns", "networking", "tcp/ip", "load balancer"]
JavaScript: ["javascript", "node.js", "nodejs", "typescript", "es6", "express"]
React:      ["react", "reactjs", "redux", "next.js"]
Backend:    ["rest api", "restful", "api development", "microservices", "backend", "authentication", "spring boot", "django", "flask"]
Cloud:      ["aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "terraform", "cloud"]
AI:         ["machine learning", "deep learning", "pytorch", "tensorflow", "llm", "nlp", "scikit-learn", "generative ai"]
Coding:     ["coding", "programming", "python", "java", "c++", "software development"]
```
("problem solving" appears under both DSA and Aptitude on purpose because it is ambiguous.)

## 12. Matching algorithm (`roles.py`, `matcher.py`: pure functions, unit-tested)

### 12.1 Role fit for a profile

```python
def fit(scores: dict, weights: dict, target: float = 60):
    """scores: skill -> score or None. Returns (fit_percent, skills_used) or (None, 0)."""
    num = den = 0.0
    used = 0
    for skill, w in weights.items():
        s = scores.get(skill)
        if s is None or w <= 0:
            continue                      # no data: skip, weights re-scale automatically
        num += w * min(s / target, 1.0)
        den += w
        used += 1
    return (round(100 * num / den), used) if den else (None, 0)
```
Show "based on N of M skills". If fewer than **4** skills have data, ask the student to take more exams before matching.

### 12.2 Pick the top 3 roles
Compute `fit` against every role template, sort descending, take the top 3. Their `search_queries` become the Adzuna searches.

### 12.3 Score each job
1. **Filter noise:** keep tech-looking titles; drop titles containing `senior, lead, manager, principal, architect, director, head of`. Prefer `intern, fresher, graduate, trainee, junior, entry`.
2. **Recognize the role:** count `title_keywords` hits in the job title for each role; the highest wins (ties: first in file). If no hits and the title contains `engineer|developer`, use **Software Engineer**. Otherwise drop the job.
3. **Start with that role's weights.**
4. **Synonym adjustment:** scan `title + snippet`. For each skill with at least one synonym hit, `weight[skill] += 0.10` (counted once per skill; a skill outside the template starts from 0). Then normalize so weights sum to 1.
5. **Compute `fit`** with the adjusted weights.
6. **Strengths:** normalized weight ≥ 0.10 and `score ≥ target`. **Gaps:** normalized weight ≥ 0.10 and `score / target < 0.75`.
7. **Group:** `Top matches` fit ≥ 60; `Stretch roles` 40–59; hide < 40.
8. **Rank:** by fit descending, then newest `posted_at`.

### 12.4 Worked example
Student: DSA 72, DBMS 55, Backend 40, JavaScript 50, Coding 80, Networks 30, OS 45, Aptitude 65 (target 60).
- Ratios: DSA 1.00, DBMS 0.92, Backend 0.67, JavaScript 0.83, Coding 1.00, Networks 0.50, OS 0.75, Aptitude 1.00.
- **Backend Developer role fit ≈ 86%.**
- Job "Node.js Backend Intern" with snippet "node.js, mongodb, REST API": role = Backend Developer. Hits: JavaScript, DBMS, Backend → each +0.10. Weights become DSA .20, DBMS .30, JavaScript .30, Backend .25, Coding .10, Networks .05, OS .05, Aptitude .05 (sum 1.30, normalized by dividing by 1.30). **Job fit ≈ 85%.**
- **Gap:** Backend (normalized weight about 0.19, ratio 0.67 < 0.75). **Strength:** DSA (normalized weight about 0.15, ratio 1.00). DBMS (ratio 0.92) and JavaScript (ratio 0.83) are neither a strength nor a gap. Coding has a normalized weight of about 0.08, below the 0.10 cutoff, so it is not listed. The unit test should lock these numbers.

## 13. "Find relevant jobs" (button flow)

```
POST /jobs/find
 1. Load profile (skill_scores). Fewer than 4 skills with data → friendly message.
 2. fit() against all roles → top 3 roles.
 3. For each role query: cache_key = hash(query + country + day-bucket).
      cached and younger than JOB_CACHE_HOURS → use cache (NO API call)
      else → check api_usage cap → call Adzuna → save to job_cache and jobs (dedupe by source+external_id)
 4. Score every job (12.3), write match_results, group, rank.
 5. Return the top 10 (the UI has "show more" up to about 30), split into Top matches / Stretch roles.
 6. Qwen writes a one-line "why this fits you" for the top 5 only, given profile JSON + job fit data.
```
- On Adzuna failure or the daily cap: serve cached jobs, show a banner, and point to Paste-JD.
- **UI must show "Jobs by Adzuna" attribution.** Each card: title, company, location, posted "N days ago", fit %, matched skills, missing skills, apply link.

### Adzuna client (`jobs.py`)
- Endpoint shape: `https://api.adzuna.com/v1/api/jobs/in/search/{page}` with query params `app_id`, `app_key`, `what`, `results_per_page`, `max_days_old`, `sort_by=date`. **The AI must verify exact parameter names and response fields against the official Adzuna developer docs before coding.**
- Default free limits per their terms: 25/min, 250/day, 1,000/week, 2,500/month. Enforce `ADZUNA_DAILY_CAP` (default 200) via `api_usage`, and add a small delay between calls.
- Known limitation: descriptions are truncated and links redirect through Adzuna. So tags come from the title and snippet, and the Paste-JD page handles precise analysis.
- Optional (only if time): for a top match whose company has a public Greenhouse or Lever board, fetch the full posting text (these public per-company endpoints need no key) and rescore. Verify endpoints before use.

## 14. Paste a Job Description (build first, needs no API)

```
POST /jobs/paste-jd   body {text}
 1. Qwen extracts JSON: {"role_guess": "...", "skills": ["..."], "level": "intern|fresher|junior|senior", "must_have": [], "nice_to_have": []}
 2. Code scans the FULL pasted text with the synonym dictionary (deterministic) and also maps Qwen's skills.
 3. Recognize role from role_guess + title keywords; adjust weights with synonym hits (same function as 12.3).
 4. fit(), strengths, gaps → same code as job scoring.
 5. Qwen writes a roadmap for up to 3 gap skills (3 steps each), given only the numbers.
    Each roadmap item includes a "Study this" link that pre-fills a Phase 1 question.
```
Output: fit %, matched skills, missing skills, roadmap. If the JD is unreadable or not a job post, say so.

## 15. Recruiter view

- Recruiters see only students with `recruiter_visible = 1`. Students toggle this on the profile page, with plain-language consent text.
- **Filter:** by minimum skill scores (for example DBMS ≥ 60 and DSA ≥ 50), semester and role fit. Shows a list with a scorecard and radar chart.
- **Rank by job description:** the recruiter pastes a JD. The same JD analysis gives role weights, and every visible student gets a `fit`. Show the top 20 with matched and missing skills.
- Recruiters never see passwords, answers or exam history, only profile summaries.

## 16. Post-exam explanation chat

- Available **only after submission**. Locked during an in-progress attempt (server-checked).
- Inputs to Qwen: the question, the student's answer, the correct answer, and the stored `explanation`. Qwen expands the explanation. It must not change the correct answer.
- Profile chat: "What should I study first?" uses only the profile JSON and links to Phase 1 questions.

## 17. Endpoints

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | |
| GET | `/me` | role, consent flag |
| GET | `/exams` | active exams |
| POST | `/exams/{id}/start` | creates the attempt, returns questions without answers |
| POST | `/attempts/{id}/answer` | autosave `{question_id, chosen}` |
| POST | `/attempts/{id}/code/run` | visible tests only |
| POST | `/attempts/{id}/code/submit` | all tests |
| POST | `/attempts/{id}/submit` | grade and update the profile |
| GET | `/attempts/{id}/review` | after submit only |
| POST | `/chat/review` | explanation chat (after submit) |
| GET | `/profile/me` | profile JSON and radar data |
| GET | `/profile/me/summary` | Qwen narrative |
| POST | `/student/consent` | `{recruiter_visible}` |
| POST | `/jobs/find` | the button |
| POST | `/jobs/paste-jd` | paste-JD analysis |
| GET | `/recruiter/candidates` | query params `skill=DBMS&min=60` |
| POST | `/recruiter/rank` | `{jd_text}` |

## 18. Pages (static HTML)

`login`, `dashboard`, `exams` (list), `exam` (sections, palette, timer, Monaco for coding), `review`, `profile` (radar via Chart.js, skill table, narrative, consent switch), `jobs` ("Find relevant jobs" button, grouped results), `paste_jd`, `recruiter`.

## 19. Seed and demo data

`scripts/seed_demo.py` creates: 1 admin, 1 recruiter, 5 fake students with different skill profiles (backend-strong, frontend-strong, data-strong, cloud-strong, weak-overall), a sample exam, and 3 cached jobs. This keeps the demo working even if Adzuna, Ollama or the exam are unavailable.

## 20. Acceptance tests

1. **Import validator** catches a deliberately broken question row (bad `correct`, duplicate id).
2. **Grading tests:** known answers produce exactly the expected skill score, including unanswered = wrong and difficulty weighting.
3. **No leakage:** the start-exam API response contains no `correct`, no `explanation` and no hidden tests.
4. **Server timer:** an answer posted after `deadline_at` is rejected. A page refresh preserves answers.
5. **Runner tests:** correct code passes; wrong code fails; an infinite loop times out in about 2 seconds; code using a banned import is rejected.
6. **Role templates:** every role's weights sum to 1.00.
7. **Matcher tests:** the worked example in 12.4 reproduces within ±1 point.
8. **Synonym test:** a posting saying "strong problem-solving and SQL" increases DSA, Aptitude and DBMS weights.
9. **Cache test:** a second "Find jobs" click within the cache window makes zero Adzuna calls (check `api_usage`).
10. **Low-data guard:** a student with fewer than 4 skills with data gets the "take more exams" message, not a made-up ranking.
11. **Recruiter privacy:** a student with `recruiter_visible = 0` never appears in recruiter results.
12. **Explanation chat is locked** while an attempt is in progress.

## 21. Future work (mention in the demo)

Greenhouse/Lever full-text enrichment, Jooble as a second job source, LLM tool-calling agents, React live coding, JavaScript runner via Node, adaptive difficulty, scheduled background job refresh, proctoring, Docker-isolated code execution.
