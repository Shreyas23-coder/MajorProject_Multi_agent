# 07 — UI REDESIGN SPEC

> Read `AGENTS.md` first. This file defines a **visual and usability redesign** of the existing front end in `app/static/`. It does **not** change what the backend does.

---

## 0. Decision: keep plain HTML, CSS and JavaScript (no TypeScript, no framework)

The owner asked for HTML and CSS, or TypeScript, to make the UI more beautiful. The decision for this project:

- **The look comes from design, not from the language.** TypeScript only adds type checking. It does not change how anything looks.
- TypeScript (and React, Vue, Vite) need an **npm build step**. That adds a Node toolchain and a large dependency tree, which is exactly the supply-chain risk `Docs/05_SECURE_INSTALL_PROTOCOL.md` is written to avoid. It also complicates running the project (`uvicorn` only today) and risks breaking what already works.
- So: **redesign with HTML + a proper CSS design system + small ES-module JavaScript files.** No build step.
- If the owner later wants TypeScript, it needs written approval and the npm rules in doc 05 (pinned lockfile, `--ignore-scripts`, audit). Do not add it now.

## 1. Non-negotiable constraints
1. **Do not change backend routes, JSON field names, or database schema.** Only files under `app/static/` change (plus an optional security header in `app/main.py` with approval, see 8).
2. **Do not break behavior.** If the existing JavaScript depends on element IDs or classes, keep them or update the JavaScript in the same change.
3. **Back up first:** work on a git branch `ui-redesign`. Keep the old files recoverable.
4. **No external resources at runtime:** no CDN scripts, no Google Fonts, no remote images. Use the system font stack. If a chart or code editor library is needed (Chart.js for the radar chart, Monaco for the coding round), **vendor it locally** under `app/static/vendor/` using an exact version taken from the official release, and record the version and checksum in `Docs/DEPENDENCIES.md` (follow doc 05).
5. **Never insert model output or user text with `innerHTML`.** Build DOM with `createElement` and `textContent`. This prevents script injection from model answers.
6. The owner must be able to run it with the same commands as today. No new commands.

## 2. Observations on the current UI (from a screenshot of the home page)
- The top navigation wraps onto two lines on a narrower window ("Recruiter" and "Sign out" drop down).
- The **Recruiter** link is shown to a student account. Navigation should depend on the user's role.
- A very large hero heading and a lot of empty space, with only one card. No icons, no recent activity, no progress.
- Visual hierarchy is plain. Buttons are fine but have no clear primary/secondary system.
- Ask page: answers appear as a plain list with source text glued to sentences (fixed with doc 06).

The next AI must **open every page** (`index`, `ask`, `assessment`, `profile`, `jobs`, `paste_jd`, `recruiter`, login) and note any further issues before designing.

## 3. Design direction
Clean, calm, study-focused. Light mode by default with automatic dark mode. One accent color (keep the current blue). Generous spacing, readable type, soft borders, subtle shadows. It should feel like a modern learning tool, not a dashboard template.

### Design tokens (`app/static/css/tokens.css`)
```css
:root {
  --bg: #f6f7fb;  --surface: #ffffff;  --surface-2: #f0f2f9;
  --text: #141a2a;  --muted: #5b6478;  --border: #e3e6ef;
  --primary: #3558e0;  --primary-ink: #ffffff;  --primary-soft: #eaeefe;
  --ok: #14804a;  --ok-soft: #e6f5ec;
  --warn: #a15c00;  --warn-soft: #fff3df;
  --danger: #b42318;  --danger-soft: #fdecea;
  --radius: 14px;  --radius-sm: 8px;
  --shadow: 0 1px 2px rgba(16,24,40,.06), 0 4px 16px rgba(16,24,40,.06);
  --font: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --space-1: 4px; --space-2: 8px; --space-3: 12px; --space-4: 16px; --space-6: 24px; --space-8: 32px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1320; --surface: #171c2e; --surface-2: #1e2438;
    --text: #e8ebf5; --muted: #a3acc2; --border: #2a3150;
    --primary: #7c93ff; --primary-ink: #0f1320; --primary-soft: #222a4d;
  }
}
```
Check text contrast (at least 4.5:1 for body text) with a contrast checker and adjust values if needed.

Typography: base 16px, line-height 1.6, headings 600 weight, max line length about 70 characters for answer text.

## 4. Structure
- **Desktop (1024px and wider):** left sidebar (about 240px) with icon + label links, brand at top, user menu at bottom. Content area max-width about 920px, centered.
- **Tablet and phone:** compact top bar with brand and user menu, plus a **bottom tab bar** with the main destinations (Study, Assess, Profile, Jobs, More). No wrapping navigation at any width.
- **Role-based navigation:** students see Study, Assessments, My profile, Jobs, Paste a JD. Recruiters see Recruiter. Admin sees everything. Hide links the user cannot use.
- Shared layout code in `app/static/js/layout.js` so every page uses the same shell. Icons as inline SVG (no icon CDN).

### Suggested file layout
```
app/static/
├─ css/ tokens.css, base.css, components.css, pages.css
├─ js/  api.js (fetch wrapper), layout.js (nav shell), render.js (safe DOM builders),
│       ask.js, assessment.js, profile.js, jobs.js, jd.js, recruiter.js
├─ vendor/ (locally vendored chart/editor libraries, if used)
└─ *.html (existing pages, updated to use the shared shell)
```
Keep the existing page filenames and routes.

## 5. Page specifications

### 5.1 Home (dashboard)
Replace the large hero with:
- A short greeting and one-line description.
- **Three action cards** with icon: Ask from my notes, Take an assessment, View skill profile.
- **Recent questions** (last 5, each re-openable).
- **Progress summary** only when data exists (questions asked, assessments taken, skills measured). Otherwise a friendly empty state with one clear next action.

### 5.2 Ask (the most important page)
- A **composer** at the bottom of the page (chat-style): text box, send button, and a **mode selector** (Quick, Explain, Exam 2/5/10, Compare) per `Docs/06_ANSWER_QUALITY_SPEC.md`. Optional subject filter.
- Staged progress while waiting: "Searching your notes", "Writing the answer", "Checking facts", with a subtle spinner. Announce changes with `aria-live="polite"`.
- **Answer card:**
  - Header: mode chip, confidence badge (high, medium, low), "verified N of M" text.
  - Direct answer line first, then sections: definitions, **comparison table** (horizontally scrollable on small screens), numbered points.
  - Citation **chips** beside items (for example `CN p.7`). Clicking opens a **source drawer** with the chunk excerpt and "PDF p.7" label.
  - **Not in your retrieved notes:** list of `not_covered` items, shown in a muted style.
  - **Exam tip** as a quiet callout. **Key terms** as chips.
  - **In industry** as a separate card with a readable source label, sources, and a `last reviewed` date. When absent, show "Not stated in the provided sources."
  - Footer: Copy as text, thumbs up/down, "Re-answer as: Quick / Exam / Compare".
- Left or top **history list** of recent questions.
- Not-found state: a calm message with tips, not an error look.

### 5.3 Assessments
- Section tabs, a **question palette** (answered / unanswered / flagged), server-driven countdown timer, an "autosaved" indicator, and a confirm-before-submit dialog.
- Coding round: split view, problem statement on one side, editor on the other, Run and Submit buttons, test results list. Hidden test details are never shown.
- Review page after submit: correct answers and explanations, clear right/wrong styling that does not rely on color alone (add icons and text).

### 5.4 My profile
- Radar chart of skills plus a **skill list with bars**, level chips (strong, intermediate, beginner, not enough data) and confidence labels.
- Weak topics with a **Study this** button that opens Ask with a pre-filled question.
- Recruiter visibility switch with plain-language consent text.

### 5.5 Jobs and Paste a JD
- Job **cards**: title, company, location, posted date, **fit percent** (ring or bar), matched skills as green chips, missing skills as amber chips, apply link. Groups: Top matches and Stretch roles. Show "Jobs by Adzuna" attribution.
- Paste a JD: large text area, optional tier selector, result panel with fit, strengths, gaps, roadmap with **Study this** links.

### 5.6 Recruiter
- Filter bar (skills and minimum scores), candidate table with sortable columns and a scorecard drawer. Only opted-in students appear (backend rule, unchanged).

### 5.7 Login and register
Centered card, clear errors, show/hide password, visible focus rings.

## 6. Components to build once and reuse
Button (primary, secondary, ghost), card, chip, badge, tab, drawer, dialog, table, toast, empty state, skeleton loader, form field with label and error text.

## 7. Accessibility and quality bar
- Keyboard: every control reachable and usable by keyboard, visible focus ring, logical tab order.
- Semantic HTML (`header`, `nav`, `main`, `button`, `table`, `label`). Labels for every input.
- Do not rely on color alone for meaning (add text or icon).
- Respect `prefers-reduced-motion`. Keep animations small and short.
- Touch targets at least 44px on phones. Body text never below 16px.
- No horizontal page scrolling at any width (wide tables scroll inside their own container).

## 8. Optional hardening (ask the owner first, because it touches `app/main.py`)
Add a `Content-Security-Policy` response header that allows only same-origin scripts and styles (`default-src 'self'`). This works because there are no CDN resources. It limits the damage if model output ever contains markup.

## 9. Work order (one step per approval)
1. Tokens + base CSS + shared layout shell + role-based navigation. Apply to **one** page (home) first.
2. Ask page, to match the v2 answer format in doc 06 (if v2 is not enabled yet, render the existing response fields cleanly and add the new ones when available).
3. Assessments and review.
4. Profile.
5. Jobs, Paste a JD.
6. Recruiter and login.
After each step: screenshots, a smoke test, and a commit.

## 10. Verification (required)
- Open each page at **375px, 768px and 1440px** wide (use the browser tool if the IDE has one, otherwise the owner checks by resizing). Confirm: no wrapping or overlapping navigation, no horizontal page scroll, readable text.
- Smoke test as a student: register or log in, ask a question, open a source chip, start and submit an assessment, open the profile, run a job search, paste a JD. Then as a recruiter: open the recruiter page.
- Run the existing `pytest` suite. It must pass as before.
- Check the browser console for errors on every page.
- Report anything not tested.

## 11. Done when
- Navigation never wraps, and shows only role-appropriate links.
- All pages share one visual system (tokens, components) and look consistent in light and dark mode.
- The Ask page shows the answer card with separate citation chips, a readable comparison table, and no glued source text.
- No `innerHTML` is used with dynamic text.
- Existing features still work, and the owner has approved the screenshots.
