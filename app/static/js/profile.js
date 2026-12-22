"use strict";

(() => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const demoMode = new URLSearchParams(window.location.search).get("demo") === "1";
  const demo = window.VC_DEMO_DATA;
  const byId = (id) => document.getElementById(id);
  let profileState = null;

  function averageScore(skills) {
    const values = ui.skillOrder.map((name) => ui.readScore(skills, name)).filter((value) => value !== null);
    return values.length ? Math.round(values.reduce((sum, value) => sum + value, 0) / values.length) : null;
  }

  function levelClass(label) {
    if (label === "Strong") return "is-strong";
    if (label === "Intermediate") return "is-intermediate";
    if (label === "Beginner") return "is-beginner";
    return "is-empty";
  }

  function renderSkills(skills) {
    const root = byId("skill-rows");
    root.replaceChildren();
    ui.skillOrder.forEach((name) => {
      const value = skills && skills[name] ? skills[name] : {};
      const score = ui.readScore(skills, name);
      const row = document.createElement("div");
      row.className = "vc-skill-row";
      const title = document.createElement("span");
      title.className = "vc-skill-name";
      title.textContent = name;
      const meter = document.createElement("span");
      meter.className = "vc-skill-bar";
      meter.setAttribute("role", "meter");
      meter.setAttribute("aria-valuemin", "0");
      meter.setAttribute("aria-valuemax", "100");
      meter.setAttribute("aria-valuenow", score === null ? "0" : String(score));
      meter.setAttribute("aria-label", name + " score");
      const fill = document.createElement("span");
      fill.style.width = (score === null ? 0 : score) + "%";
      meter.append(fill);
      const number = document.createElement("span");
      number.className = "vc-skill-score";
      number.textContent = score === null ? "—" : String(Math.round(score));
      const label = ui.levelFor(score);
      const level = document.createElement("span");
      level.className = "vc-level-chip " + levelClass(label);
      level.textContent = label;
      row.append(title, meter, number, level);
      if (value.confidence === "low") {
        const confidence = document.createElement("span");
        confidence.className = "vc-confidence-note";
        confidence.textContent = "Low confidence · based on a small number of questions";
        row.append(confidence);
      }
      root.append(row);
    });
  }

  function renderTopics(profile) {
    const topics = Array.isArray(profile.weak_topics) ? profile.weak_topics.slice(0, 3) : [];
    const summary = byId("profile-summary");
    const chips = byId("profile-topic-links");
    chips.replaceChildren();
    if (!topics.length) {
      summary.textContent = "Complete more assessments to see topic-level guidance for your profile.";
      return;
    }
    summary.textContent = "Your assessment history suggests these topics may benefit from another review.";
    topics.forEach((topic) => {
      const link = document.createElement("a");
      link.className = "vc-topic-chip";
      link.href = "/static/ask.html?q=" + encodeURIComponent("Explain " + topic);
      link.textContent = "Review " + topic;
      chips.append(link);
    });
  }

  function updateConsent(value, message) {
    const button = byId("consent-toggle");
    button.setAttribute("aria-checked", String(Boolean(value)));
    button.title = value ? "Recruiter visibility is on" : "Recruiter visibility is off";
    byId("consent-status").textContent = message || (value ? "Your skill summary is visible to recruiters." : "Your profile is private to recruiters.");
  }

  async function bindConsent() {
    const button = byId("consent-toggle");
    updateConsent(Boolean(profileState.recruiter_visible));
    button.addEventListener("click", async () => {
      const next = button.getAttribute("aria-checked") !== "true";
      if (demoMode) {
        profileState.recruiter_visible = next;
        updateConsent(next, "Demo preview · this preference was not saved.");
        return;
      }
      button.disabled = true;
      const result = await ui.api("/phase2/recruiter-visibility", {
        method: "PATCH",
        body: JSON.stringify({ visible: next })
      });
      button.disabled = false;
      if (!result.ok) {
        updateConsent(profileState.recruiter_visible, result.message);
        return;
      }
      profileState.recruiter_visible = Boolean(result.data.recruiter_visible);
      updateConsent(profileState.recruiter_visible, profileState.recruiter_visible ? "Recruiters can now see your skill summary." : "Your profile is hidden from recruiters.");
    });
  }

  function render(user, profile) {
    profileState = profile;
    ui.injectNav("profile", user);
    byId("profile-name").textContent = user.name || "Student";
    byId("profile-avatar").textContent = ui.initials(user.name);
    const details = [];
    if (user.usn) details.push(user.usn);
    if (profile.semester) details.push(profile.semester + " semester");
    if (profile.branch) details.push(profile.branch);
    if (profile.college) details.push(profile.college);
    if (profile.city) details.push(profile.city);
    byId("profile-meta").textContent = details.length ? details.join(" · ") : "Skill progress from submitted assessments";
    const overall = averageScore(profile.skills || {});
    ui.renderRing(byId("profile-overall-ring"), overall, { label: overall === null ? "Overall score not yet available" : overall + "% overall" });
    ui.renderRadar(byId("profile-radar"), profile.skills || {});
    renderSkills(profile.skills || {});
    renderTopics(profile);
    bindConsent();
    if (demoMode) {
      const badge = document.createElement("p");
      badge.className = "vc-demo-badge";
      badge.textContent = "DEMO PREVIEW · Sample scores";
      document.querySelector(".vc-shell").prepend(badge);
    }
    ui.revealOnScroll();
  }

  async function start() {
    if (demoMode) {
      render(demo.user, demo.profile);
      return;
    }
    const identity = await ui.api("/auth/me");
    if (!identity.ok) {
      window.location.replace("/static/login.html");
      return;
    }
    if (identity.data.role !== "student") {
      window.location.replace("/static/recruiter.html");
      return;
    }
    const result = await ui.api("/phase2/profile");
    if (!result.ok) {
      byId("consent-status").textContent = result.message;
      ui.toast(result.message, "error");
      return;
    }
    render(identity.data, result.data || {});
  }

  start();
})();
