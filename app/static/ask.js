const byId = (id) => document.getElementById(id);
let currentQuestion = "";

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
  ui.injectNav("ask", identity.data);
})();

function addText(parent, tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text || "";
  if (className) node.className = className;
  parent.append(node);
  return node;
}

function citationLabels(answer, ids) {
  const chunks = new Map(
    (answer.citation_chunks || []).map((chunk) => [
      chunk.id,
      `${chunk.subject || "Study notes"} · ${chunk.file || "Document"} · PDF p.${chunk.page ?? "?"}`,
    ]),
  );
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
  bullets.forEach((bullet) => addText(list, "li", bullet));
  root.append(list);
}

function appendIndustryBullets(root, bullets) {
  const items = (bullets || [])
    .map((item) => (typeof item === "string" ? item : item?.text))
    .filter((text) => typeof text === "string" && text.trim());
  if (!items.length) return;
  const list = document.createElement("ul");
  list.className = "industry-summary-list";
  items.forEach((text) => addText(list, "li", text));
  root.append(list);
}

function renderStructuredAnswer(root, answer) {
  const structured = answer.answer;
  if (!structured || !Array.isArray(structured.sections)) return false;

  const isEnriched = answer.answer_style === "enriched" || Boolean(answer.has_general_knowledge);
  const allCitationIds = [];

  if (structured.summary) {
    addText(root, "p", structured.summary, "answer-summary");
    if (Array.isArray(structured.summary_cites)) {
      allCitationIds.push(...structured.summary_cites);
    }
  }

  for (const section of structured.sections) {
    addText(root, "h3", section.heading || "Key points");
    if (section.type === "table" && Array.isArray(section.columns) && Array.isArray(section.rows)) {
      const table = document.createElement("table");
      const head = document.createElement("thead");
      const headingRow = document.createElement("tr");
      section.columns.forEach((column) => {
        const cell = addText(headingRow, "th", column);
        cell.scope = "col";
      });
      head.append(headingRow);
      table.append(head);
      const body = document.createElement("tbody");
      section.rows.forEach((row) => {
        const tableRow = document.createElement("tr");
        (row.cells || []).forEach((value) => addText(tableRow, "td", value));
        if (Array.isArray(row.cites)) {
          allCitationIds.push(...row.cites);
        }
        body.append(tableRow);
      });
      table.append(body);
      root.append(table);
    } else {
      const list = document.createElement("ul");
      (section.items || []).forEach((item) => {
        const line = document.createElement("li");
        addText(line, "span", item.text || "");
        if (Array.isArray(item.cites)) {
          allCitationIds.push(...item.cites);
        }
        list.append(line);
      });
      if (list.childElementCount) root.append(list);
    }
  }

  const uniqueCitations = citationLabels(answer, allCitationIds);
  if (uniqueCitations.length) {
    const sourcesSection = document.createElement("div");
    sourcesSection.className = "answer-sources";
    addText(sourcesSection, "h4", "References / Cited Notes");
    const sourcesList = document.createElement("ul");
    uniqueCitations.forEach((label) => addText(sourcesList, "li", label));
    sourcesSection.append(sourcesList);
    root.append(sourcesSection);
  }

  return true;
}

function renderAnswer(answer) {
  const root = byId("answer");
  root.replaceChildren();
  root.classList.remove("hidden");

  const isEnriched = answer.answer_style === "enriched" || Boolean(answer.has_general_knowledge);

  if (answer.message && !answer.answer?.sections?.length) {
    addText(root, "p", answer.message, "message");
  }

  if (answer.mode) {
    const label = answer.marks ? `${answer.mode} · ${answer.marks} marks` : answer.mode;
    addText(root, "small", label, "eyebrow");
  }

  const concept = answer.concept || {};
  const conceptCard = document.createElement("section");
  conceptCard.className = "answer-section";
  const conceptHeading = addText(conceptCard, "h2", `Concept · ${concept.title || "Syllabus-aligned"}`);
  conceptHeading.dataset.step = "01";
  const hasStructuredAnswer = renderStructuredAnswer(conceptCard, answer);
  if (!hasStructuredAnswer && concept.bullets?.length) {
    const list = document.createElement("ul");
    const allBulletCites = [];
    for (const bullet of concept.bullets) {
      const item = document.createElement("li");
      item.textContent = bullet.text;
      if (bullet.citations?.length) {
        allBulletCites.push(...bullet.citations);
      }
      list.append(item);
    }
    conceptCard.append(list);
    const uniqueBulletCites = [...new Set(allBulletCites.filter(Boolean))];
    if (uniqueBulletCites.length) {
      const sourcesSection = document.createElement("div");
      sourcesSection.className = "answer-sources";
      addText(sourcesSection, "h4", "References / Cited Notes");
      const sourcesList = document.createElement("ul");
      uniqueBulletCites.forEach((label) => addText(sourcesList, "li", label));
      sourcesSection.append(sourcesList);
      conceptCard.append(sourcesSection);
    }
  }
  const examTip = answer.answer?.exam_tip || concept.exam_tip;
  const keyTerms = answer.answer?.key_terms || concept.key_terms;
  if (examTip) addText(conceptCard, "p", `How to write this in the exam: ${examTip}`);
  if (keyTerms?.length) addText(conceptCard, "p", `Key terms: ${keyTerms.join(", ")}`);
  if (answer.answer?.not_covered?.length) {
    addText(conceptCard, "h3", "Not in your retrieved notes");
    const missing = document.createElement("ul");
    answer.answer.not_covered.forEach((item) => addText(missing, "li", item, "muted"));
    conceptCard.append(missing);
  }
  const conceptHasContent = Boolean(
    answer.answer?.summary
      || answer.answer?.sections?.length
      || concept.bullets?.length
      || examTip
      || keyTerms?.length
      || answer.answer?.not_covered?.length
  );

  const industry = answer.industry || {};
  const industryCard = document.createElement("section");
  industryCard.className = "answer-section";
  const industryHeading = addText(industryCard, "h2", "In industry · Curated notes");
  industryHeading.dataset.step = "02";
  if (!industry.available) {
    addText(industryCard, "p", industry.label || "Not stated in the provided sources.");
  } else if (industry.mode === "model_knowledge") {
    addText(industryCard, "p", "General Qwen knowledge; this was not supported by your local Trend notes. Verify important or current details.");
    appendIndustrySummary(industryCard, industry.general_context || "");
  } else {
    if (industry.bullets?.length) appendIndustryBullets(industryCard, industry.bullets);
    else if (industry.summary) appendIndustrySummary(industryCard, industry.summary);
    for (const [label, values] of [["Use cases", industry.use_cases], ["Tools", industry.tools]]) {
      if (values?.length) {
        addText(industryCard, "h3", label);
        const list = document.createElement("ul");
        values.forEach((value) => addText(list, "li", typeof value === "string" ? value : value.text));
        industryCard.append(list);
      }
    }
    if (industry.examples?.length) {
      addText(industryCard, "h3", "Examples");
      industry.examples.forEach((example) => addText(industryCard, "p", `${example.company || "Example"}: ${example.what || ""}`));
    }
    if (industry.case_study?.text) addText(industryCard, "p", `Case study: ${industry.case_study.text}`);
    if (industry.project_idea?.text) addText(industryCard, "p", `Project idea: ${industry.project_idea.text}`);
    if (industry.sources?.length) addText(industryCard, "small", `Local sources: ${industry.sources.join(", ")}`);
    if (industry.label) addText(industryCard, "p", industry.label, "muted");
    if (industry.last_reviewed) addText(industryCard, "small", `Last reviewed: ${industry.last_reviewed}`);
    if (industry.source_urls?.length) {
      addText(industryCard, "h3", "Curated sources");
      const list = document.createElement("ul");
      industry.source_urls.forEach((url) => addText(list, "li", url));
      industryCard.append(list);
    }
  }
  if (conceptHasContent) root.append(conceptCard);
  root.append(industryCard);

  const extraButton = document.createElement("button");
  extraButton.type = "button";
  extraButton.className = "button secondary";
  extraButton.textContent = "Add AI extra explanation";
  const extraCard = document.createElement("section");
  extraCard.className = "industry-extra-card hidden";
  extraCard.setAttribute("aria-live", "polite");
  extraButton.addEventListener("click", async () => {
    extraButton.disabled = true;
    extraButton.textContent = "Writing optional explanation…";
    extraCard.replaceChildren();
    addText(extraCard, "p", "Asking Qwen for a separate general-knowledge explanation…");
    extraCard.classList.remove("hidden");
    try {
      const response = await fetch("/industry-extra", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: currentQuestion, topic: concept.title || "" }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
      extraCard.replaceChildren();
      addText(extraCard, "h3", body.label || "Extra explanation (AI general knowledge, not from your notes or curated sources). It may contain mistakes; check your textbook.");
      if (body.available && body.bullets?.length) {
        const list = document.createElement("ul");
        body.bullets.slice(0, 5).forEach((bullet) => addText(list, "li", bullet));
        extraCard.append(list);
      } else {
        addText(extraCard, "p", "Qwen could not produce a safe extra explanation for this topic.");
      }
    } catch (error) {
      extraCard.replaceChildren();
      addText(extraCard, "p", error.message);
    } finally {
      extraButton.disabled = false;
      extraButton.textContent = "Add AI extra explanation";
    }
  });
  if (!answer.message?.startsWith("This study assistant answers")) {
    root.append(extraButton, extraCard);
  }

  if (answer.sources?.length) {
    const sourcesCard = document.createElement("section");
    sourcesCard.className = "answer-section";
    addText(sourcesCard, "h3", "Sources in your notes");
    const list = document.createElement("ul");
    answer.sources.forEach((source) => addText(list, "li", `${source.subject || "Document"} · ${source.file} · p.${source.page}`, "source-chip"));
    sourcesCard.append(list);
    root.append(sourcesCard);
  }
  const status = answer.validation?.passed ? "claims checked" : "some claims removed or not confirmed";
  const verified = answer.validation?.claims_checked != null
    ? ` · verified ${answer.validation.supported || 0} of ${answer.validation.claims_checked}`
    : "";
  addText(root, "small", `Confidence: ${answer.confidence || "low"} · ${status}${verified} · ${answer.latency_seconds ?? "?"} seconds`);

  if (answer.event_id) {
    const actions = document.createElement("div");
    actions.className = "actions";
    for (const [label, helpful] of [["Helpful", true], ["Not helpful", false]]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button secondary";
      button.textContent = label;
      button.addEventListener("click", async () => {
        const response = await fetch("/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ event_id: answer.event_id, helpful }),
        });
        byId("progress").textContent = response.ok ? "Thanks, your feedback was saved." : "Could not save feedback.";
      });
      actions.append(button);
    }
    root.append(actions);
  }
}

async function readEvents(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) >= 0) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = frame.split(/\r?\n/).find((line) => line.startsWith("data: "));
      if (!data) continue;
      const event = JSON.parse(data.slice(6));
      if (event.type === "progress") byId("progress").textContent = event.step;
      if (event.type === "final") renderAnswer(event.answer);
      if (event.type === "error") throw new Error(event.message);
    }
    if (done) break;
  }
}

byId("ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = byId("ask-button");
  currentQuestion = byId("query").value;
  button.disabled = true;
  byId("progress").textContent = "Connecting to Ollama…";
  byId("answer").classList.add("hidden");
  try {
    const selectedMode = byId("answer-mode").value;
    const mode = selectedMode.startsWith("exam-") ? "exam" : selectedMode === "auto" ? null : selectedMode;
    const marks = selectedMode.startsWith("exam-") ? Number(selectedMode.slice(5)) : null;
    const answerStyle = document.querySelector('input[name="answer-style"]:checked')?.value || "strict";
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: currentQuestion, mode, marks, answer_style: answerStyle }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Request failed (${response.status})`);
    }
    await readEvents(response);
    byId("progress").textContent = "Done.";
  } catch (error) {
    byId("progress").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

const styleRadios = document.querySelectorAll('input[name="answer-style"]');
const styleSummary = document.querySelector(".answer-style-toggle summary");
const toolbarHint = document.querySelector(".toolbar > small");
if (styleRadios.length && styleSummary) {
  styleRadios.forEach((radio) => {
    radio.addEventListener("change", () => {
      const isEnriched = radio.value === "enriched";
      styleSummary.textContent = isEnriched ? "Answer style: Enriched" : "Answer style: Strict";
      if (toolbarHint) {
        toolbarHint.textContent = isEnriched
          ? "Enriched mode: notes + general AI knowledge."
          : "Answers cite only your uploaded notes.";
      }
    });
  });
}

const answerMode = byId("answer-mode");
const answerModeButtons = [...document.querySelectorAll(".answer-mode-option")];
const answerModeSummary = document.querySelector(".answer-format summary");
const answerFormatDetails = document.querySelector(".answer-format");
if (answerMode && answerModeButtons.length && answerModeSummary) {
  const syncAnswerMode = (value) => {
    const selected = answerModeButtons.find((option) => option.dataset.answerMode === value)
      || answerModeButtons[0];
    answerMode.value = selected.dataset.answerMode;
    answerModeSummary.textContent = `Answer format: ${selected.textContent.trim()}`;
    answerModeButtons.forEach((option) => {
      const isSelected = option === selected;
      option.classList.toggle("is-selected", isSelected);
      option.setAttribute("aria-pressed", String(isSelected));
    });
  };

  syncAnswerMode(answerMode.value);
  answerModeButtons.forEach((option) => {
    option.addEventListener("click", () => {
      syncAnswerMode(option.dataset.answerMode);
      answerMode.dispatchEvent(new Event("change", { bubbles: true }));
      if (answerFormatDetails) answerFormatDetails.open = false;
      answerModeSummary.focus();
    });
  });
}
