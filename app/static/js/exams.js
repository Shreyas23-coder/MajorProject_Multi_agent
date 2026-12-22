"use strict";

(() => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const demoMode = new URLSearchParams(window.location.search).get("demo") === "1";
  const demo = window.VC_DEMO_DATA;
  const root = document.getElementById("exam-list");
  const message = document.getElementById("exams-message");

  function add(parent, tag, text, className) {
    const node = document.createElement(tag);
    if (text !== null && text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    parent.append(node);
    return node;
  }

  function createCard(item, index) {
    const card = document.createElement("article");
    card.className = "vc-card vc-exam-card vc-reveal";
    const head = add(card, "div", null, "vc-exam-card-head");
    const tile = add(head, "span", null, "vc-exam-icon" + (index % 3 === 1 ? " is-sky" : index % 3 === 2 ? " is-cyan" : ""));
    tile.append(ui.icon("document"));
    const bestScore = item.best_score ?? item.best;
    if (bestScore !== null && bestScore !== undefined) {
      const best = add(head, "span", null, "vc-exam-best");
      best.append(ui.icon("spark"));
      add(best, "span", "Best: " + bestScore);
    }
    add(card, "h2", item.title || "Practice assessment");
    const available = item.available_on ? formatDate(item.available_on) : (item.semester ? "Semester " + item.semester : "Practice set");
    add(card, "p", item.available_on ? "Available " + available : available, "vc-exam-available");
    const meta = add(card, "div", null, "vc-exam-meta");
    const duration = add(meta, "span", null);
    duration.append(ui.icon("clock"), document.createTextNode(item.duration_min ? item.duration_min + "m" : "Timed"));
    if (item.question_count) {
      const questions = add(meta, "span", null);
      questions.append(ui.icon("document"), document.createTextNode(item.question_count + "q"));
    }
    if (item.section_count) {
      const sections = add(meta, "span", null);
      sections.append(ui.icon("layers"), document.createTextNode(item.section_count + "s"));
    } else if (item.semester) {
      const semester = add(meta, "span", null);
      semester.append(ui.icon("layers"), document.createTextNode("Sem " + item.semester));
    }
    const button = add(card, "button", null, "vc-button vc-button-primary");
    button.type = "button";
    button.append(document.createTextNode(bestScore !== null && bestScore !== undefined ? "Retake " : "Start "));
    const arrow = document.createElement("span");
    arrow.className = "vc-arrow-chip";
    button.append(arrow);
    button.addEventListener("click", () => startExam(item, button));
    return card;
  }

  function formatDate(value) {
    const date = new Date(value + "T00:00:00");
    return Number.isNaN(date.getTime())
      ? value
      : new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(date);
  }

  async function startExam(item, button) {
    if (demoMode) {
      ui.toast("Demo preview only. Sign in to start a real assessment.");
      return;
    }
    button.disabled = true;
    button.firstChild.textContent = "Starting… ";
    const result = await ui.api("/phase2/exams/" + encodeURIComponent(item.id) + "/attempts", { method: "POST" });
    if (!result.ok) {
      button.disabled = false;
      button.firstChild.textContent = "Start ";
      message.textContent = result.message;
      message.classList.add("is-error");
      return;
    }
    const attemptId = result.data && result.data.id;
    if (!attemptId) {
      button.disabled = false;
      message.textContent = "The server started the exam but did not return an attempt ID.";
      message.classList.add("is-error");
      return;
    }
    window.location.href = "/static/assessment.html?attempt=" + encodeURIComponent(attemptId);
  }

  function render(exams) {
    root.replaceChildren();
    if (!Array.isArray(exams) || !exams.length) {
      const empty = document.createElement("article");
      empty.className = "vc-card vc-jobs-empty";
      const title = add(empty, "h2", "No assessments available right now");
      add(empty, "p", "Check back after practice sets have been added.");
      root.append(empty);
      return;
    }
    exams.forEach((item, index) => root.append(createCard(item, index)));
    ui.revealOnScroll();
  }

  async function start() {
    if (demoMode) {
      ui.injectNav("exams", demo.user);
      render(demo.exams);
      const badge = document.createElement("p");
      badge.className = "vc-demo-badge";
      badge.textContent = "DEMO PREVIEW · Sample assessment cards";
      document.querySelector(".vc-shell").prepend(badge);
      return;
    }
    const identity = await ui.api("/auth/me");
    if (!identity.ok || identity.data.role !== "student") {
      window.location.replace(identity.ok ? "/static/recruiter.html" : "/static/login.html");
      return;
    }
    ui.injectNav("exams", identity.data);
    const result = await ui.api("/phase2/exams");
    if (!result.ok) {
      message.textContent = result.message;
      message.classList.add("is-error");
      render([]);
      return;
    }
    render(result.data);
  }

  start();
})();
