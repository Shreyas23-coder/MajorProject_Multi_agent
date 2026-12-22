const jdForm = document.getElementById("jd-form");
const jdMessage = document.getElementById("message");
const jdResult = document.getElementById("result");
const jdSubmit = jdForm.querySelector('[type="submit"]');

(async () => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const identity = await ui.api("/auth/me");
  if (!identity.ok) {
    window.location.replace("/static/login.html");
    return;
  }
  if (identity.data.role === "recruiter") {
    window.location.replace("/static/recruiter.html");
    return;
  }
  ui.injectNav("jobs", identity.data);
})();

function jdNode(parent, tag, value, className = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = value ?? "";
  parent.append(node);
  return node;
}

function renderSkillGroup(parent, heading, values, scores, className) {
  const section = document.createElement("section");
  section.className = "jd-skill-group";
  jdNode(section, "h3", heading);
  if (!values.length) {
    jdNode(section, "p", "None identified", "jd-empty-list");
  } else {
    const list = document.createElement("ul");
    list.className = `jd-skill-list ${className}`;
    for (const skill of values) {
      const item = document.createElement("li");
      const score = scores?.[skill];
      item.textContent = score === null || score === undefined ? skill : `${skill} · ${score}`;
      list.append(item);
    }
    section.append(list);
  }
  parent.append(section);
}

function renderCodeResult(body) {
  jdResult.replaceChildren();
  const codeCard = document.createElement("section");
  codeCard.className = "jd-code-result";
  const headingRow = document.createElement("div");
  headingRow.className = "jd-result-heading";
  jdNode(headingRow, "h2", body.role || "Job match");
  const modeChip = jdNode(headingRow, "span", body.analysis_mode || "code_only", "jd-mode-chip");
  codeCard.append(headingRow);

  const overview = document.createElement("div");
  overview.className = "jd-overview";
  const ring = document.createElement("div");
  ring.className = "jd-fit-ring";
  const fit = Number.isFinite(Number(body.fit)) && body.fit !== null ? Number(body.fit) : null;
  if (fit !== null) ring.style.setProperty("--jd-fit", `${Math.max(0, Math.min(fit, 100))}%`);
  ring.setAttribute("aria-label", fit === null ? "Fit unavailable" : `${fit}% fit`);
  jdNode(ring, "strong", fit === null ? "—" : `${fit}%`);
  jdNode(ring, "span", fit === null ? "No fit" : "Fit");
  overview.append(ring);
  const summary = document.createElement("div");
  summary.className = "jd-overview-copy";
  jdNode(summary, "span", body.verdict || "More assessment data needed", `jd-verdict-chip verdict-${body.verdict || "pending"}`);
  jdNode(summary, "p", fit === null
    ? body.message
    : `${body.skills_used} tracked profile skills used in the match.`);
  overview.append(summary);
  codeCard.append(overview);

  if (body.level_warning) jdNode(codeCard, "p", body.level_warning, "jd-level-warning");

  const skillGrid = document.createElement("div");
  skillGrid.className = "jd-skill-grid";
  renderSkillGroup(skillGrid, "Must-have skills", body.must_have || [], body.skill_scores, "jd-must-skills");
  renderSkillGroup(skillGrid, "Nice-to-have skills", body.nice_to_have || [], body.skill_scores, "jd-nice-skills");
  renderSkillGroup(skillGrid, "Strengths", body.strengths || [], body.skill_scores, "jd-strengths");
  renderSkillGroup(skillGrid, "Partial", body.partial || [], body.skill_scores, "jd-partial");
  renderSkillGroup(skillGrid, "Gaps", body.gaps || [], body.skill_scores, "jd-gaps");
  codeCard.append(skillGrid);

  if (body.message && fit !== null) jdNode(codeCard, "p", body.message, "jd-result-message");

  const aiCard = document.createElement("section");
  aiCard.className = "jd-ai-card";
  aiCard.setAttribute("aria-busy", "true");
  jdNode(aiCard, "h2", "Job-fit explanation and next steps");
  const aiStatus = jdNode(aiCard, "p", "Qwen is preparing the explanation. A correction retry can take up to two minutes.", "jd-ai-status");
  const aiNotice = document.createElement("p");
  aiNotice.className = "jd-ai-notice";
  aiNotice.hidden = true;
  const aiContent = document.createElement("div");
  aiContent.className = "jd-ai-content";
  const fallback = document.createElement("div");
  fallback.className = "jd-fallback-roadmap";
  jdResult.append(codeCard, aiCard);
  return { modeChip, aiCard, aiStatus, aiNotice, aiContent, fallback, body };
}

function renderFallbackRoadmap(state) {
  if (!state.body.roadmap?.length || state.fallback.childElementCount) return;
  jdNode(state.fallback, "h3", "Learning roadmap");
  for (const step of state.body.roadmap) jdNode(state.fallback, "p", step);
  state.aiCard.append(state.fallback);
}

function renderAiExplanation(state, body) {
  state.modeChip.textContent = body.analysis_mode || "code_only";
  state.aiCard.setAttribute("aria-busy", "false");
  state.aiStatus.textContent = "";
  const heading = state.aiCard.querySelector("h2");
  heading.textContent = body.analysis_mode === "code_plus_ai" ? "AI explanation" : "Profile-based guidance";
  state.aiCard.replaceChildren(heading, state.aiStatus, state.aiNotice, state.aiContent);
  state.aiNotice.hidden = !body.ai_notice;
  state.aiNotice.textContent = body.ai_notice || "";
  if (body.analysis_mode !== "code_plus_ai") {
    if (body.summary) jdNode(state.aiContent, "p", body.summary);
    if (body.why?.length) {
      jdNode(state.aiContent, "h3", "Your profile signals");
      const list = document.createElement("ul");
      for (const item of body.why) jdNode(list, "li", item);
      state.aiContent.append(list);
    }
    if (body.advice) jdNode(state.aiContent, "p", body.advice, "jd-ai-advice");
    renderFallbackRoadmap(state);
    return;
  }

  if (body.summary) jdNode(state.aiContent, "p", body.summary);
  if (body.why?.length) {
    jdNode(state.aiContent, "h3", "Why this fit");
    const list = document.createElement("ul");
    for (const item of body.why) jdNode(list, "li", item);
    state.aiContent.append(list);
  }
  if (body.advice) jdNode(state.aiContent, "p", body.advice, "jd-ai-advice");
  if (body.ai_roadmap?.length) {
    jdNode(state.aiContent, "h3", "Learning roadmap");
    for (const item of body.ai_roadmap) {
      const article = document.createElement("article");
      article.className = "jd-roadmap-item";
      jdNode(article, "h4", item.skill);
      const list = document.createElement("ol");
      for (const step of item.steps) jdNode(list, "li", step);
      article.append(list);
      const link = document.createElement("a");
      link.href = `/static/ask.html?q=${encodeURIComponent(`Explain ${item.skill}`)}`;
      link.textContent = "Study this →";
      article.append(link);
      state.aiContent.append(article);
    }
  }
}

async function postAnalysis(path, values) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}

jdForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  jdSubmit.disabled = true;
  jdMessage.classList.remove("error");
  jdMessage.textContent = "Analyzing from your assessment profile…";
  jdResult.classList.add("hidden");
  const values = Object.fromEntries(new FormData(jdForm));
  try {
    const codeResult = await postAnalysis("/phase2/jd/analyze", values);
    const state = renderCodeResult(codeResult);
    jdResult.classList.remove("hidden");
    jdMessage.textContent = "Your code-based match is ready.";
    try {
      const explanation = await postAnalysis("/phase2/jd/explain", values);
      renderAiExplanation(state, explanation);
      if (explanation.ai_notice) jdMessage.textContent = explanation.ai_notice;
    } catch (_error) {
      renderAiExplanation(state, {
        analysis_mode: "code_only",
        ai_notice: "AI explanation unavailable: request failed.",
      });
      jdMessage.textContent = "Your code-based match is ready.";
    } finally {
      state.aiStatus.textContent = "";
      state.aiCard.setAttribute("aria-busy", "false");
    }
  } catch (error) {
    jdMessage.textContent = error.message;
    jdMessage.classList.add("error");
  } finally {
    jdSubmit.disabled = false;
  }
});
