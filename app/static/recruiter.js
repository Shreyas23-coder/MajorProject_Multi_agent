const recruiterForm = document.getElementById("recruiter-form");
const recruiterMessage = document.getElementById("message");
const candidateRoot = document.getElementById("candidates");

(async () => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const identity = await ui.api("/auth/me");
  if (!identity.ok) {
    window.location.replace("/static/login.html");
    return;
  }
  ui.injectNav("recruiter", identity.data);
})();

recruiterForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  recruiterMessage.textContent = "Ranking opted-in candidates…";
  candidateRoot.replaceChildren();
  try {
    const response = await fetch("/phase2/recruiter/rank", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries(new FormData(recruiterForm))),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
    recruiterMessage.textContent = `${body.visible_candidates} students opted in.`;
    for (const candidate of body.candidates) {
      const card = document.createElement("article");
      card.className = "panel question-card";
      const add = (tag, text) => { const node = document.createElement(tag); node.textContent = text ?? ""; card.append(node); };
      add("h2", candidate.name);
      add("p", `${candidate.semester ? `Semester ${candidate.semester}` : "Semester not listed"}${candidate.branch ? ` · ${candidate.branch}` : ""}`);
      add("p", candidate.fit === null ? "Not enough assessment data" : `${candidate.fit}% fit · ${candidate.role}`);
      add("p", `Strengths: ${candidate.strengths.join(", ") || "None identified"}`);
      add("p", `Gaps: ${candidate.gaps.join(", ") || "None identified"}`);
      candidateRoot.append(card);
    }
  } catch (error) {
    recruiterMessage.textContent = error.message;
    recruiterMessage.classList.add("error");
  }
});
