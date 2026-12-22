const historyStatus = document.getElementById("history-status");
const historyList = document.getElementById("history-list");

function historyText(parent, tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text == null ? "" : String(text);
  if (className) element.className = className;
  parent.append(element);
  return element;
}

function historyDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function citationText(answer, ids) {
  const chunks = new Map((answer.citation_chunks || []).map((chunk) => [
    chunk.id,
    `${chunk.subject || "Study notes"} · ${chunk.file || "Document"} · PDF p.${chunk.page ?? "?"}`
  ]));
  return [...new Set((ids || []).map((id) => chunks.get(id)).filter(Boolean))];
}

function industrySummaryBullets(value) {
  let text = String(value || "")
    .replace(/\[[^\]]*\|\s*What it is in industry[^\]]*\]\s*/gi, "")
    .replace(/\[([^\]]+)\]\((?:https?:\/\/[^)]+)\)/gi, "$1")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/__([^_]+)__/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/(^|\s)[*_]([^*_]+)[*_](?=\s|$)/g, "$1$2")
    .replace(/\s+/g, " ")
    .trim();
  const abbreviationMark = "\uE000";
  text = text.replace(/\b(e\.g|i\.e|etc|vs)\./gi, `$1${abbreviationMark}`);
  text = text.replace(/([.!?])\s+(?=[A-Z0-9["'])/g, "$1\n");
  text = text.replaceAll(abbreviationMark, ".");
  return text.split(/\n+/).map((part) => part.trim().replace(/^[-*#\s]+/, "")).filter(Boolean);
}

function appendIndustrySummary(root, value) {
  const bullets = industrySummaryBullets(value);
  if (!bullets.length) return;
  const list = document.createElement("ul");
  list.className = "industry-summary-list";
  bullets.forEach((bullet) => historyText(list, "li", bullet));
  root.append(list);
}

function appendIndustryBullets(root, bullets) {
  const items = (bullets || [])
    .map((item) => (typeof item === "string" ? item : item?.text))
    .filter((text) => typeof text === "string" && text.trim());
  if (!items.length) return;
  const list = document.createElement("ul");
  list.className = "industry-summary-list";
  items.forEach((text) => historyText(list, "li", text));
  root.append(list);
}

function renderSavedAnswer(root, answer) {
  root.replaceChildren();
  if (answer.message) historyText(root, "p", answer.message, "vc-muted");
  if (answer.marks || answer.mode) {
    const format = answer.marks
      ? `${answer.marks}-mark ${answer.mode === "compare" ? "comparison" : "exam"} answer`
      : `${answer.mode} answer`;
    historyText(root, "p", format, "vc-muted");
  }

  const concept = answer.concept || {};
  const conceptTitle = concept.title || "Answer from your notes";
  historyText(root, "h3", `Concept · ${conceptTitle}`);
  const structured = answer.answer;
  if (structured?.summary) historyText(root, "p", structured.summary);
  if (Array.isArray(structured?.sections)) {
    structured.sections.forEach((section) => {
      historyText(root, "h4", section.heading || "Key points");
      if (Array.isArray(section.items) && section.items.length) {
        const list = document.createElement("ul");
        section.items.forEach((item) => {
          const line = document.createElement("li");
          historyText(line, "span", item.text || "");
          const sources = citationText(answer, item.cites);
          if (sources.length) historyText(line, "small", `Source: ${sources.join("; ")}`);
          list.append(line);
        });
        root.append(list);
      }
      if (Array.isArray(section.rows) && section.rows.length) {
        const list = document.createElement("ul");
        section.rows.forEach((row) => historyText(list, "li", (row.cells || []).join(" · ")));
        root.append(list);
      }
    });
  } else if (Array.isArray(concept.bullets)) {
    const list = document.createElement("ul");
    concept.bullets.forEach((bullet) => {
      const line = document.createElement("li");
      historyText(line, "span", bullet.text || "");
      if (bullet.citations?.length) historyText(line, "small", `Source: ${bullet.citations.join("; ")}`);
      list.append(line);
    });
    root.append(list);
  } else if (!structured?.summary && !answer.message) {
    historyText(root, "p", "The saved answer is unavailable.", "vc-muted");
  }

  const industry = answer.industry || {};
  if (industry.available || industry.label) {
    historyText(root, "h3", "In industry");
    if (industry.bullets?.length) appendIndustryBullets(root, industry.bullets);
    else if (industry.summary) appendIndustrySummary(root, industry.summary);
    else historyText(root, "p", industry.label || "No industry note was saved.");
    if (industry.sources?.length) historyText(root, "small", `Sources: ${industry.sources.join(", ")}`);
  }
  if (answer.sources?.length) {
    historyText(root, "h3", "Sources in your notes");
    const list = document.createElement("ul");
    answer.sources.forEach((source) => historyText(list, "li", `${source.subject || "Document"} · ${source.file || "Source"} · p.${source.page ?? "?"}`));
    root.append(list);
  }
}

function makeHistoryCard(event) {
  const card = document.createElement("article");
  card.className = "vc-card vc-history-entry";
  const top = document.createElement("div");
  top.className = "vc-history-entry-top";
  const heading = historyText(top, "h2", event.query || "Untitled question");
  heading.className = "vc-history-question";
  const meta = [event.topic, event.subject, event.module ? `Module ${event.module}` : "", event.confidence ? `${event.confidence} confidence` : ""]
    .filter(Boolean).join(" · ");
  historyText(card, "p", meta || "Study assistant conversation", "vc-history-meta");
  const time = historyText(card, "time", historyDate(event.ts), "vc-history-date");
  time.dateTime = event.ts || "";
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "vc-button vc-button-secondary vc-history-toggle";
  toggle.textContent = "View answer";
  const answerPanel = document.createElement("section");
  answerPanel.className = "vc-history-answer";
  answerPanel.hidden = true;
  answerPanel.setAttribute("aria-label", "Saved answer");
  let savedAnswer;
  let loading = false;
  toggle.addEventListener("click", async () => {
    if (!answerPanel.hidden) {
      answerPanel.hidden = true;
      toggle.textContent = "View answer";
      return;
    }
    answerPanel.hidden = false;
    toggle.textContent = "Hide answer";
    if (savedAnswer) return;
    if (loading) return;
    loading = true;
    toggle.disabled = true;
    answerPanel.replaceChildren();
    historyText(answerPanel, "p", "Loading saved answer…", "vc-muted");
    try {
      const response = await fetch(`/progress/event/${encodeURIComponent(event.id)}`);
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail || "Could not open this saved answer.");
      savedAnswer = body;
      renderSavedAnswer(answerPanel, body);
    } catch (error) {
      answerPanel.replaceChildren();
      historyText(answerPanel, "p", error.message, "vc-history-error");
    } finally {
      loading = false;
      toggle.disabled = false;
    }
  });
  top.append(toggle);
  card.prepend(top);
  card.append(answerPanel);
  return card;
}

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
  ui.injectNav("history", identity.data);
  try {
    const response = await fetch("/progress");
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Could not load your study history.");
    const events = Array.isArray(body.events) ? body.events : [];
    historyStatus.textContent = events.length ? `${events.length} recent question${events.length === 1 ? "" : "s"}` : "No questions saved yet. Your completed Ask answers will appear here.";
    historyStatus.classList.toggle("vc-history-empty", events.length === 0);
    events.forEach((event) => historyList.append(makeHistoryCard(event)));
  } catch (error) {
    historyStatus.textContent = error.message;
    historyStatus.classList.add("vc-history-error");
  }
})();
