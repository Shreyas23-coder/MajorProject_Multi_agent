const $ = (id) => document.getElementById(id);
let activeAttempt = null;
let timerHandle = null;
let submitting = false;
const pendingAnswerSaves = new Set();
let activeQuestionIndex = 0;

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
  for (const [index, item] of exams.entries()) {
    const card = document.createElement("article");
    card.className = `vc-card vc-exam-card vc-reveal${index % 3 === 1 ? " is-sky" : index % 3 === 2 ? " is-cyan" : ""}`;

    const head = document.createElement("div");
    head.className = "vc-exam-card-head";
    const icon = document.createElement("span");
    icon.className = `vc-exam-icon${index % 3 === 1 ? " is-sky" : index % 3 === 2 ? " is-cyan" : ""}`;
    icon.append(window.VTUCompass.icon("document"));
    head.append(icon);

    const bestScore = item.best_score ?? item.best;
    if (bestScore !== null && bestScore !== undefined && Number.isFinite(Number(bestScore))) {
      const best = document.createElement("span");
      best.className = "vc-exam-best";
      best.append(window.VTUCompass.icon("spark"), document.createTextNode(`Best: ${bestScore}`));
      head.append(best);
    }
    card.append(head);

    addText(card, "h2", item.title);
    const availability = item.available || (item.semester ? `Semester ${item.semester}` : "");
    if (availability) addText(card, "p", availability, "vc-exam-available");

    const metadata = [];
    if (item.duration_min !== null && item.duration_min !== undefined) {
      metadata.push(["clock", `${item.duration_min}m`]);
    }
    if (item.question_count !== null && item.question_count !== undefined) {
      metadata.push(["document", `${item.question_count}q`]);
    }
    if (item.section_count !== null && item.section_count !== undefined) {
      metadata.push(["layers", `${item.section_count}s`]);
    }
    if (metadata.length) {
      const meta = document.createElement("div");
      meta.className = "vc-exam-meta";
      metadata.forEach(([iconName, value]) => {
        const itemMeta = document.createElement("span");
        itemMeta.append(window.VTUCompass.icon(iconName), document.createTextNode(value));
        meta.append(itemMeta);
      });
      card.append(meta);
    }

    const button = addText(card, "button", bestScore === null || bestScore === undefined ? "Start" : "Retake", "vc-button vc-button-primary");
    button.type = "button";
    button.append(document.createElement("span"));
    button.lastElementChild.className = "vc-arrow-chip";
    button.addEventListener("click", async () => {
      try {
        activeAttempt = await api(`/phase2/exams/${item.id}/attempts`, { method: "POST", body: "{}" });
        history.replaceState(null, "", `?attempt=${activeAttempt.id}`);
        showAttempt(activeAttempt);
      } catch (error) { message(error.message, true); }
    });
    root.append(card);
  }
  window.VTUCompass?.revealOnScroll();
}

function questionSection(item) {
  return item.section_name || item.skill || "Section";
}

function renderQuestions(attempt) {
  const root = $("questions");
  root.replaceChildren();
  const tabs = $("section-tabs");
  const palette = $("question-palette");
  tabs.replaceChildren();
  palette.replaceChildren();
  const codingSectionName = attempt.coding_section_name || "Coding";
  const sectionNames = [...new Set(attempt.questions.map(questionSection))];
  const sections = [...sectionNames, ...(attempt.coding_problems.length ? [codingSectionName] : [])];
  for (const [index, sectionName] of sectionNames.entries()) {
    const tab = addText(tabs, "button", sectionName);
    tab.type = "button";
    tab.classList.toggle("active", index === 0);
    tab.addEventListener("click", () => {
      activeQuestionIndex = attempt.questions.findIndex((item) => questionSection(item) === sectionName);
      updateCurrentQuestion();
    });
  }
  if (attempt.coding_problems.length) {
    const tab = addText(tabs, "button", codingSectionName);
    tab.type = "button";
    tab.addEventListener("click", () => {
      activeQuestionIndex = attempt.questions.length;
      updateCurrentQuestion();
    });
  }
  for (const [index, item] of attempt.questions.entries()) {
    const jump = addText(palette, "button", String(item.position + 1));
    jump.type = "button";
    jump.setAttribute("aria-label", `Go to question ${item.position + 1}`);
    jump.classList.toggle("answered", Boolean(item.chosen));
    jump.addEventListener("click", () => {
      activeQuestionIndex = index;
      updateCurrentQuestion();
    });
  }
  for (const [index, item] of attempt.questions.entries()) {
    const card = document.createElement("article");
    card.className = "question-card panel exam-question-card";
    card.id = `question-${index}`;
    addText(card, "span", `${questionSection(item)}${item.topic ? ` · ${item.topic}` : ""} · ${item.difficulty}`, "badge");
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
        const savePromise = api(`/phase2/attempts/${attempt.id}/answers`, {
          method: "POST",
          body: JSON.stringify({ question_id: item.id, chosen: letter }),
        });
        pendingAnswerSaves.add(savePromise);
        try {
          await savePromise;
          item.chosen = letter;
          const paletteButton = palette.children[index];
          paletteButton?.classList.add("answered");
          const nowAnswered = root.querySelectorAll("input[type=radio]:checked").length;
          updateCurrentQuestion();
          $("question-position").textContent = `${activeQuestionIndex + 1} of ${attempt.questions.length + attempt.coding_problems.length} · ${nowAnswered} of ${attempt.questions.length} answered`;
          message("Answer saved.");
        } catch (error) { message(error.message, true); }
        finally { pendingAnswerSaves.delete(savePromise); }
      });
      label.append(input, document.createTextNode(`${letter}. ${text}`));
      fieldset.append(label);
    }
    card.append(fieldset);
    root.append(card);
  }
  for (const [problemIndex, problem] of attempt.coding_problems.entries()) {
    const card = document.createElement("article");
    card.className = "question-card panel exam-question-card coding-card";
    card.id = `question-${attempt.questions.length + problemIndex}`;
    addText(card, "h2", problem.title);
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

  function updateCurrentQuestion() {
    const cards = [...root.querySelectorAll(".exam-question-card")];
    const current = attempt.questions[activeQuestionIndex];
    const currentSection = current ? questionSection(current) : codingSectionName;
    const groupIndex = sections.indexOf(currentSection);
    const isCoding = !current;
    const sectionQuestions = isCoding
      ? attempt.coding_problems.length
      : attempt.questions.filter((item) => questionSection(item) === currentSection).length;
    const questionInSection = isCoding
      ? activeQuestionIndex - attempt.questions.length + 1
      : attempt.questions.slice(0, activeQuestionIndex).filter((item) => questionSection(item) === currentSection).length + 1;
    const answeredCount = attempt.questions.filter((item) => item.chosen).length;
    $("question-progress").textContent = `Section ${groupIndex + 1} of ${sections.length} · Question ${questionInSection} of ${sectionQuestions}`;
    $("question-position").textContent = `${activeQuestionIndex + 1} of ${cards.length} · ${answeredCount} of ${attempt.questions.length} answered`;
    cards.forEach((card, index) => card.classList.toggle("is-current", index === activeQuestionIndex));
    [...tabs.children].forEach((button, index) => button.classList.toggle("active", sections[index] === currentSection));
    [...palette.children].forEach((button, index) => {
      button.classList.toggle("current", index === activeQuestionIndex);
      button.classList.toggle("answered", Boolean(attempt.questions[index]?.chosen));
      if (index === activeQuestionIndex) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    });
    $("previous-question").disabled = activeQuestionIndex === 0;
    $("next-question").disabled = activeQuestionIndex >= cards.length - 1;
  }

  $("previous-question").onclick = () => {
    if (activeQuestionIndex > 0) {
      activeQuestionIndex -= 1;
      updateCurrentQuestion();
    }
  };
  $("next-question").onclick = () => {
    if (activeQuestionIndex < root.querySelectorAll(".exam-question-card").length - 1) {
      activeQuestionIndex += 1;
      updateCurrentQuestion();
    }
  };
  updateCurrentQuestion();
}

function showAttempt(attempt) {
  activeAttempt = attempt;
  $("exam-list")?.classList.add("hidden");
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
  try {
    const pending = [...pendingAnswerSaves];
    if (pending.length) {
      const saves = await Promise.allSettled(pending);
      if (saves.some((save) => save.status === "rejected")) {
        throw new Error("An answer is still saving. Check your connection and submit again.");
      }
    }
    clearInterval(timerHandle);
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
    const identity = await api("/auth/me");
    window.VTUCompass?.injectNav("exams", identity);
    const attemptId = new URLSearchParams(location.search).get("attempt");
    if (attemptId) showAttempt(await api(`/phase2/attempts/${attemptId}`));
    else window.location.replace("/static/exams.html");
  } catch (error) {
    message(error.message, true);
    if (error.message.includes("sign in")) addText($("exam-list"), "p", "Return to the home page and sign in to see exams.");
  }
})();
