# Prompt for Next LLM - Hybrid Answer Mode Implementation

Copy and paste this entire prompt to the next LLM.

---

## Context

You are working on the VTU Compass project at `C:\Users\NISHANTH\Projects\MyProject`. This is a local-first web app for VTU engineering students with two phases:
- Phase 1: RAG study assistant that answers from student's notes with citations
- Phase 2: Exams, skill profiles, and job matching

## Current Problem

The current Phase 1 is "grounded-only" - it answers ONLY from retrieved notes. If notes are sparse, answers are thin or say "Not found". The user wants ChatGPT-style behavior where the LLM uses both retrieved notes AND its own knowledge to give richer answers, while still being exam-safe.

## Your Task

Implement a **hybrid answer mode** with a UI switch that allows the user to choose between:
- **Strict mode (default):** Uses only retrieved notes. For exam preparation - 100% syllabus-aligned.
- **Enriched mode:** Uses retrieved notes as primary source, but allows LLM to fill gaps with general knowledge. Each part is labeled ("From your notes" vs "From general AI knowledge"). Citations only for note-sourced parts.

## Implementation Requirements

### 1. Add UI Mode Switch

**File: `app/static/ask.html`**
- Add a mode switch control below the answer format selector
- Label: "Answer style: Strict (notes only) | Enriched (notes + AI)"
- Default: Strict
- Add a short help text explaining the difference

**File: `app/static/ask.js`**
- Capture the selected answer_style in the form submission
- Send it as `answer_style` parameter to `/ask` endpoint
- Show a clear indicator in the answer if enriched mode was used

### 2. Backend Changes

**File: `app/phase1/routes.py`**
- Add `answer_style: Literal["strict", "enriched"] | None = None` to `AskRequest` model
- Pass `answer_style` to the graph state

**File: `app/phase1/agents_v2.py`**
- Update the Engineering agent prompt to support both modes:
  - Strict mode: Keep current prompt ("Use ONLY the provided chunks")
  - Enriched mode: New prompt that says:
    - "Start with the provided chunks from the student's notes."
    - "If the chunks don't cover something essential for a complete answer, you may add general knowledge."
    - "Every factual point from notes must cite the chunk id."
    - "Points from general knowledge must be labeled '[General knowledge]' and must not cite a chunk."
    - "Do not invent statistics, dates, or company-specific claims from general knowledge."
- Update the prompt to include the answer_style in the system message
- Ensure the output format supports both note-sourced and general-knowledge items

**File: `app/phase1/agents.py`**
- Update validation logic:
  - Only reject unsupported claims that cite chunks
  - Do not reject general-knowledge items (those without citations)
  - Keep validation for note-sourced claims strict
  - Add a field to indicate if any general-knowledge content was added

### 3. Response Format

The final JSON should include:
```json
{
  "answer_style": "strict" | "enriched",
  "answer": {
    "summary": "...",
    "summary_cites": ["c1"],  // only if from notes
    "sections": [
      {
        "type": "points",
        "heading": "Key points from your notes",
        "items": [
          {"text": "...", "cites": ["c1"], "source": "notes"}
        ]
      },
      {
        "type": "points",
        "heading": "Additional context from general knowledge",
        "items": [
          {"text": "...", "cites": [], "source": "general"}
        ]
      }
    ]
  }
}
```

### 4. UI Rendering

**File: `app/static/ask.js`**
- Render note-sourced items with citation chips (current behavior)
- Render general-knowledge items without citations, with a subtle label "[General knowledge]"
- Show a banner at the top of the answer if enriched mode was used: "This answer includes general AI knowledge that may not match your syllabus exactly. Verify important details with your textbook."

### 5. Industry Section

Keep the existing "Add AI extra explanation" button as-is. It already handles this pattern correctly.

### 6. Testing

**File: `tests/test_answer_v2.py`**
- Add test for strict mode (current behavior preserved)
- Add test for enriched mode with mocked chat response that includes general-knowledge items
- Test that validation only rejects unsupported note claims
- Test that general-knowledge items pass validation

### 7. Complete Website UI Review

Review all static pages for UI improvements:
- `app/static/index.html` - Home page
- `app/static/ask.html` - Ask page (already adding mode switch)
- `app/static/assessment.html` - Exam page
- `app/static/profile.html` - Profile page
- `app/static/jobs.html` - Jobs page
- `app/static/paste_jd.html` - Job description analysis page
- `app/static/recruiter.html` - Recruiter page
- `app/static/style.css` - Shared styles

Look for:
- Consistent spacing and alignment
- Readable typography
- Clear visual hierarchy
- Responsive behavior (mobile-friendly)
- Missing labels or instructions
- Any confusing UI elements

Make small, focused improvements. Do not redesign the entire site.

## Constraints

- Do NOT modify `.env`, model settings, database schema, or dependencies
- Do NOT modify `Data/engineering/`, `Data/trend/`, or `app.db`
- Keep existing API fields where possible, add new fields for enriched mode
- Test with mocked data first, then live Ollama
- Read all relevant docs first: `AGENTS.md`, `Docs/01_PROJECT_CONTEXT.md`, `Docs/03_PHASE1_SPEC.md`, `Docs/06_ANSWER_QUALITY_SPEC.md`
- Update `Docs/HANDOFF.md` and `Docs/PROGRESS.md` after completion
- Run focused tests: `.\.venv\Scripts\python.exe -m pytest -q --tb=line tests/test_answer_v2.py tests/test_phase1_answer_quality.py`

## Verification Steps

1. Implement the changes
2. Run focused tests with mocks
3. Start the app: `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload`
4. Test in browser:
   - Ask "what is ai" with Strict mode - should only use notes
   - Ask "what is ai" with Enriched mode - should use notes + general knowledge
   - Verify citations appear only for note-sourced content
   - Verify general-knowledge items are labeled
5. Update documentation

## Final Deliverables

1. All code changes
2. Updated tests
3. Updated HANDOFF.md with what changed
4. Updated PROGRESS.md with completion status
5. Suggested git commit message

Begin by reading the project documentation and existing code, then provide an implementation plan before making changes.
