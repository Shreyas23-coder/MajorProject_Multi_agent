const $ = (id) => document.getElementById(id);
let activeAttempt = null;
let timerHandle = null;
let submitting = false;

function message(text, error = false) {
  const node = $("message");
  node.textContent = text;
  node.classList.toggle("error", error);
}

async function api(url, options = {}) {
  const response = await fetch(url, { ...options, headers: { "Content-Type": "application/json", ...(options.headers || {}) } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

function addText(parent, tag, value, className = "") {
  const node = document.createElement(tag);
  node.textContent = value ?? "";
  if (className) node.className = className;
  parent.append(node);
  return node;
}

async function loadExams() {
  const exams = await api("/phase2/exams");
  const root = $("exams");
  root.replaceChildren();
  if (!exams.length) {
    addText(root, "p", "No exams are available yet. Add human-reviewed questions, import them, then create an exam.");
    return;
  }
  for (const item of exams) {
    const card = document.createElement("article");
    card.className = "question-card panel";
    addText(card, "h3", item.title);
    addText(card, "p", `${item.duration_min} minutes${item.semester ? ` · Semester ${item.semester}` : ""}`);
    const button = addText(card, "button", "Start exam");
    button.type = "button";
    button.addEventListener("click", async () => {
      try {
        activeAttempt = await api(`/phase2/exams/${item.id}/attempts`, { method: "POST", body: "{}" });
        history.replaceState(null, "", `?attempt=${activeAttempt.id}`);
        showAttempt(activeAttempt);
      } catch (error) { message(error.message, true); }
    });
    root.append(card);
  }
}

function renderQuestions(attempt) {
  const root = $("questions");
  root.replaceChildren();
  for (const item of attempt.questions) {
    const card = document.createElement("article");
    card.className = "question-card panel";
    addText(card, "span", `${item.skill}${item.topic ? ` · ${item.topic}` : ""} · ${item.difficulty}`, "badge");
    const fieldset = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = `${item.position + 1}. ${item.question}`;
    fieldset.append(legend);
    for (const [letter, text] of Object.entries(item.options)) {
      const label = document.createElement("label");
      label.className = "option";
      const input = document.createElement("input");
      input.type = "radio";
      input.name = item.id;
      input.value = letter;
      input.checked = item.chosen === letter;
      input.addEventListener("change", async () => {
        try {
          await api(`/phase2/attempts/${attempt.id}/answers`, { method: "POST", body: JSON.stringify({ question_id: item.id, chosen: letter }) });
          message("Answer saved.");
        } catch (error) { message(error.message, true); }
      });
      label.append(input, document.createTextNode(`${letter}. ${text}`));
      fieldset.append(label);
    }
    card.append(fieldset);
    root.append(card);
  }
  for (const problem of attempt.coding_problems) {
    const card = document.createElement("article");
    card.className = "question-card panel";
    addText(card, "h3", `${problem.position + 1}. ${problem.title}`);
    addText(card, "span", `${problem.difficulty} · ${problem.topic}`, "badge");
    addText(card, "p", problem.statement);
    const code = document.createElement("textarea");
    code.className = "code-input";
    code.rows = 16;
    code.spellcheck = false;
    code.setAttribute("aria-label", `Python solution for ${problem.title}`);
    code.value = problem.starter_code;
    card.append(code);
    const controls = document.createElement("div");
    controls.className = "actions";
    const runButton = addText(controls, "button", "Run visible examples");
    runButton.type = "button";
    const submitButton = addText(controls, "button", "Submit solution");
    submitButton.type = "button";
    const resultArea = document.createElement("pre");
    resultArea.setAttribute("aria-live", "polite");
    const runOrSubmit = async (submit) => {
      if (submit && !confirm("Submit this solution with hidden tests? You cannot change the exam paper afterward.")) return;
      runButton.disabled = submitButton.disabled = true;
      resultArea.textContent = submit ? "Grading all tests…" : "Running visible examples…";
      try {
        const action = submit ? "submit" : "run";
        const data = await api(`/phase2/attempts/${attempt.id}/problems/${encodeURIComponent(problem.id)}/${action}`, {
          method: "POST",
          body: JSON.stringify({ code: code.value }),
        });
        if (submit) {
          resultArea.textContent = `Score: ${data.score}/100 · ${data.passed}/${data.total} tests passed${data.ai_review_notice ? `\nReview note: ${data.ai_review_notice}` : ""}`;
          if (data.ai_review?.comments?.length) resultArea.textContent += `\n${data.ai_review.comments.join("\n")}`;
        } else {
          resultArea.textContent = data.visible_results.map((item) => `Example ${item.case}: ${item.passed ? "passed" : item.message}`).join("\n");
        }
      } catch (error) {
        resultArea.textContent = error.message;
      } finally {
        runButton.disabled = submitButton.disabled = false;
      }
    };
    runButton.addEventListener("click", () => runOrSubmit(false));
    submitButton.addEventListener("click", () => runOrSubmit(true));
    controls.append(runButton, submitButton);
    card.append(controls, resultArea);
    if (problem.examples.length) {
      addText(card, "h4", "Visible examples");
      for (const example of problem.examples) addText(card, "pre", `${JSON.stringify(example.input)} → ${JSON.stringify(example.expected)}`);
    }
    root.append(card);
  }
}

function showAttempt(attempt) {
  activeAttempt = attempt;
  $("exam-list").classList.add("hidden");
  $("attempt-panel").classList.remove("hidden");
  $("exam-title").textContent = attempt.title;
  if (attempt.status === "in_progress") {
    renderQuestions(attempt);
    startTimer(attempt.deadline_at);
  } else {
    $("attempt-panel").classList.add("hidden");
    showReview(attempt.id);
  }
}

function startTimer(deadline) {
  clearInterval(timerHandle);
  const update = async () => {
    const seconds = Math.max(0, Math.floor((new Date(deadline).getTime() - Date.now()) / 1000));
    $("timer").textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")} remaining`;
    if (seconds === 0 && !submitting) await submitExam(true);
  };
  update();
  timerHandle = setInterval(update, 1000);
}

async function submitExam(auto = false) {
  if (!activeAttempt || submitting) return;
  if (!auto && !confirm("Submit your answers now? You cannot change them afterward.")) return;
  submitting = true;
  clearInterval(timerHandle);
  try {
    const result = await api(`/phase2/attempts/${activeAttempt.id}/submit`, { method: "POST", body: "{}" });
    message(`${auto ? "Time ended. " : ""}Submitted: ${result.correct_answers} of ${result.total_questions} MCQs correct.`);
    await showReview(activeAttempt.id);
  } catch (error) { message(error.message, true); submitting = false; }
}

async function showReview(attemptId) {
  const data = await api(`/phase2/attempts/${attemptId}/review`);
  $("attempt-panel").classList.add("hidden");
  $("review-panel").classList.remove("hidden");
  const root = $("review");
  root.replaceChildren();
  for (const item of data.questions) {
    const card = document.createElement("article");
    card.className = "question-card";
    addText(card, "h3", item.question);
    addText(card, "p", `Your answer: ${item.chosen || "Unanswered"} · Correct: ${item.correct}`, "badge");
    if (item.explanation) addText(card, "p", item.explanation);
    root.append(card);
  }
}

$("submit-exam")?.addEventListener("click", () => submitExam());

(async () => {
  try {
    await api("/auth/me");
    const attemptId = new URLSearchParams(location.search).get("attempt");
    if (attemptId) showAttempt(await api(`/phase2/attempts/${attemptId}`));
    else await loadExams();
  } catch (error) {
    message(error.message, true);
    if (error.message.includes("sign in")) addText($("exam-list"), "p", "Return to the home page and sign in to see exams.");
  }
})();
