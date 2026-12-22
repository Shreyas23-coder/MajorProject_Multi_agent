"use strict";

(() => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const demoMode = new URLSearchParams(window.location.search).get("demo") === "1";
  const demo = window.VC_DEMO_DATA;
  const byId = (id) => document.getElementById(id);

  function averageScore(skills) {
    const values = ui.skillOrder.map((name) => ui.readScore(skills, name)).filter((value) => value !== null);
    return values.length ? Math.round(values.reduce((sum, value) => sum + value, 0) / values.length) : null;
  }

  function renderRecommended(profile) {
    const content = byId("recommended-job-content");
    const ring = byId("recommended-ring");
    let job = null;
    let resultTime = null;
    if (demoMode) {
      job = demo.jobs[0];
    } else {
      try {
        const saved = JSON.parse(sessionStorage.getItem("vc_jobs_last") || "null");
        resultTime = saved && saved.updatedAt;
        const raw = saved && saved.response && saved.response.jobs;
        if (Array.isArray(raw)) job = raw.find((item) => Number(item.fit) >= 40) || null;
      } catch (_) {
        job = null;
      }
    }
    content.replaceChildren();
    if (job && job.fit !== null && job.fit !== undefined) {
      ui.renderRing(ring, job.fit, { compact: true, label: String(job.fit) + "% fit" });
      const block = document.createElement("div");
      block.className = "vc-recommended-content";
      const title = document.createElement("h2");
      title.textContent = job.title || "Recommended role";
      const company = document.createElement("p");
      company.className = "vc-recommended-company";
      company.textContent = [job.company, job.location].filter(Boolean).join(" · ");
      const why = document.createElement("p");
      why.className = "vc-recommended-why";
      why.textContent = job.why_fit || job.snippet || "Based on the skills in your current profile.";
      const actions = document.createElement("div");
      actions.className = "vc-recommended-actions";
      const profileLink = document.createElement("a");
      profileLink.className = "vc-button vc-button-secondary";
      profileLink.href = "/static/profile.html";
      profileLink.textContent = "Analyze my profile";
      const jobsLink = document.createElement("a");
      jobsLink.href = "/static/jobs.html";
      jobsLink.textContent = "See all jobs →";
      actions.append(profileLink, jobsLink);
      block.append(title, company, why, actions);
      content.append(block);
      if (resultTime) byId("recommended-ring").setAttribute("title", "Last refreshed " + ui.relativeTime(resultTime));
      return;
    }
    ui.renderRing(ring, averageScore(profile.skills), { compact: true, label: "Profile score preview" });
    const block = document.createElement("div");
    block.className = "vc-recommended-content";
    const title = document.createElement("h2");
    title.textContent = "Find your next opportunity";
    const helper = document.createElement("p");
    helper.className = "vc-recommended-why";
    helper.textContent = "Refresh jobs to see roles matched to your assessed skills.";
    const link = document.createElement("a");
    link.className = "vc-button vc-button-primary";
    link.href = "/static/jobs.html";
    link.textContent = "Find matching jobs";
    link.append(document.createElement("span"));
    link.lastChild.className = "vc-arrow-chip";
    block.append(title, helper, link);
    content.append(block);
  }

  function renderTopics(profile) {
    const root = byId("weak-topics-list");
    root.replaceChildren();
    const topics = Array.isArray(profile.weak_topics) ? profile.weak_topics.slice(0, 3) : [];
    if (!topics.length) {
      const empty = document.createElement("p");
      empty.className = "vc-empty-inline";
      empty.textContent = "Topic insights will appear after you complete more assessments.";
      root.append(empty);
      return;
    }
    topics.forEach((topic) => {
      const row = document.createElement("div");
      row.className = "vc-topic-row";
      const title = document.createElement("a");
      title.href = "/static/ask.html?q=" + encodeURIComponent("Explain " + topic);
      title.textContent = topic;
      const subject = document.createElement("span");
      subject.textContent = "Review this topic from your notes";
      const action = document.createElement("a");
      action.className = "vc-topic-link";
      action.href = title.href;
      action.textContent = "Study this →";
      row.append(title, subject, action);
      root.append(row);
    });
  }

  function renderExam(exams) {
    const root = byId("upcoming-exam");
    root.replaceChildren();
    const item = Array.isArray(exams) ? exams[0] : null;
    if (!item) {
      const empty = document.createElement("p");
      empty.className = "vc-empty-inline";
      empty.textContent = "No active assessments are available right now.";
      root.append(empty);
      return;
    }
    const block = document.createElement("div");
    block.className = "vc-exam-summary";
    const title = document.createElement("h2");
    title.textContent = item.title || "Practice assessment";
    const stats = document.createElement("div");
    stats.className = "vc-stat-row";
    const statValues = [
      item.duration_min ? [String(item.duration_min), "minutes"] : null,
      item.question_count ? [String(item.question_count), "questions"] : null,
      item.section_count ? [String(item.section_count), "sections"] : null,
      !item.question_count && !item.section_count && item.semester ? ["Sem " + item.semester, "semester"] : null
    ].filter(Boolean);
    statValues.forEach(([value, label]) => {
      const tile = document.createElement("div");
      tile.className = "vc-stat-tile";
      const statValue = document.createElement("strong");
      statValue.textContent = value;
      const statLabel = document.createElement("span");
      statLabel.textContent = label;
      tile.append(statValue, statLabel);
      stats.append(tile);
    });
    const link = document.createElement("a");
    link.href = "/static/exams.html";
    link.className = "vc-button vc-button-primary";
    link.textContent = "Start exam";
    link.append(document.createElement("span"));
    link.lastChild.className = "vc-arrow-chip";
    block.append(title, stats, link);
    root.append(block);
  }

  function render(user, profile, exams) {
    ui.injectNav("dashboard", user);
    byId("welcome-title").textContent = "Welcome back, " + String(user.name || "student").split(/\s+/)[0];
    const semester = profile.semester ? profile.semester + ordinal(profile.semester) + " semester" : "VTU student";
    const branch = profile.branch ? " " + profile.branch : "";
    const college = profile.college ? " · " + profile.college : "";
    byId("welcome-meta").textContent = semester + branch + college;
    const overall = averageScore(profile.skills || {});
    ui.renderRing(byId("overall-ring"), overall, { label: overall === null ? "Overall score not yet available" : overall + "% overall" });
    ui.renderRadar(byId("dashboard-radar"), profile.skills || {});
    renderRecommended(profile);
    renderTopics(profile);
    renderExam(exams);
    byId("ask-icon").append(ui.icon("spark"));
    byId("radar-icon").append(ui.icon("compass"));
    byId("weak-icon").append(ui.icon("spark"));
    byId("exam-icon").append(ui.icon("calendar"));
    document.getElementById("dashboard-ask").addEventListener("submit", (event) => {
      event.preventDefault();
      const value = byId("dashboard-question").value.trim();
      if (value) window.location.href = "/static/ask.html?q=" + encodeURIComponent(value);
    });
    if (demoMode) {
      const badge = document.createElement("p");
      badge.className = "vc-demo-badge";
      badge.textContent = "DEMO PREVIEW · Sample profile and jobs";
      document.querySelector(".vc-shell").prepend(badge);
    }
    ui.revealOnScroll();
  }

  function ordinal(value) {
    const n = Number(value);
    const last = n % 10;
    const lastTwo = n % 100;
    if (lastTwo >= 11 && lastTwo <= 13) return "th";
    return last === 1 ? "st" : last === 2 ? "nd" : last === 3 ? "rd" : "th";
  }

  async function start() {
    if (demoMode) {
      render(demo.user, demo.profile, demo.exams);
      return;
    }
    const identity = await ui.api("/auth/me");
    if (!identity.ok) {
      window.location.replace("/static/login.html");
      return;
    }
    if (identity.data.role === "recruiter") {
      window.location.replace("/static/recruiter.html");
      return;
    }
    const [profile, exams] = await Promise.all([ui.api("/phase2/profile"), ui.api("/phase2/exams")]);
    if (!profile.ok) {
      if (profile.status === 401 || profile.status === 403) window.location.replace("/static/login.html");
      else ui.toast(profile.message, "error");
      return;
    }
    render(identity.data, profile.data || {}, exams.ok ? exams.data : []);
  }

  start();
})();
