const byId = (id) => document.getElementById(id);
let currentQuestion = "";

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

function renderStructuredAnswer(root, answer) {
  const structured = answer.answer;
  if (!structured || !Array.isArray(structured.sections)) return false;

  if (structured.summary) {
    addText(root, "p", structured.summary, "answer-summary");
    const citations = citationLabels(answer, structured.summary_cites);
    if (citations.length) addText(root, "small", `Source: ${citations.join("; ")}`);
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
        const citations = citationLabels(answer, row.cites);
        if (citations.length && tableRow.cells.length) {
          addText(tableRow.cells[0], "small", `Source: ${citations.join("; ")}`);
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
        const citations = citationLabels(answer, item.cites);
        if (citations.length) addText(line, "small", `Source: ${citations.join("; ")}`);
        list.append(line);
      });
      if (list.childElementCount) root.append(list);
    }
  }
  return true;
}

function renderAnswer(answer) {
  const root = byId("answer");
  root.replaceChildren();
  root.classList.remove("hidden");
  if (answer.message) addText(root, "p", answer.message, "message");

  if (answer.mode) {
    const label = answer.marks ? `${answer.mode} · ${answer.marks} marks` : answer.mode;
    addText(root, "small", label, "eyebrow");
  }

  const concept = answer.concept || {};
  addText(root, "h2", concept.title || "Concept");
  const hasStructuredAnswer = renderStructuredAnswer(root, answer);
  if (!hasStructuredAnswer && concept.bullets?.length) {
    const list = document.createElement("ul");
    for (const bullet of concept.bullets) {
      const item = document.createElement("li");
      item.textContent = bullet.text;
      if (bullet.citations?.length) addText(item, "small", `Source: ${bullet.citations.join("; ")}`);
      list.append(item);
    }
    root.append(list);
  }
  const examTip = answer.answer?.exam_tip || concept.exam_tip;
  const keyTerms = answer.answer?.key_terms || concept.key_terms;
  if (examTip) addText(root, "p", `Exam tip: ${examTip}`);
  if (keyTerms?.length) addText(root, "p", `Key terms: ${keyTerms.join(", ")}`);
  if (answer.answer?.not_covered?.length) {
    addText(root, "h3", "Not in your retrieved notes");
    const missing = document.createElement("ul");
    answer.answer.not_covered.forEach((item) => addText(missing, "li", item, "muted"));
    root.append(missing);
  }

  const industry = answer.industry || {};
  addText(root, "h2", "In industry");
  if (!industry.available) {
    addText(root, "p", industry.label || "Not stated in the provided sources.");
  } else if (industry.mode === "model_knowledge") {
    addText(root, "p", "General Qwen knowledge; this was not supported by your local Trend notes. Verify important or current details.");
    addText(root, "p", industry.general_context || "");
  } else {
    if (industry.summary) addText(root, "p", industry.summary);
    for (const [label, values] of [["Use cases", industry.use_cases], ["Tools", industry.tools]]) {
      if (values?.length) {
        addText(root, "h3", label);
        const list = document.createElement("ul");
        values.forEach((value) => addText(list, "li", typeof value === "string" ? value : value.text));
        root.append(list);
      }
    }
    if (industry.examples?.length) {
      addText(root, "h3", "Examples");
      industry.examples.forEach((example) => addText(root, "p", `${example.company || "Example"}: ${example.what || ""}`));
    }
    if (industry.case_study?.text) addText(root, "p", `Case study: ${industry.case_study.text}`);
    if (industry.project_idea?.text) addText(root, "p", `Project idea: ${industry.project_idea.text}`);
    if (industry.sources?.length) addText(root, "small", `Local sources: ${industry.sources.join(", ")}`);
    if (industry.label) addText(root, "p", industry.label, "muted");
    if (industry.last_reviewed) addText(root, "small", `Last reviewed: ${industry.last_reviewed}`);
    if (industry.source_urls?.length) {
      addText(root, "h3", "Curated sources");
      const list = document.createElement("ul");
      industry.source_urls.forEach((url) => addText(list, "li", url));
      root.append(list);
    }
  }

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
    addText(root, "h3", "Sources from your library");
    const list = document.createElement("ul");
    answer.sources.forEach((source) => addText(list, "li", `${source.subject || "Document"} · ${source.file} · page ${source.page}`));
    root.append(list);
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
    const response = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: currentQuestion, mode, marks }),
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
