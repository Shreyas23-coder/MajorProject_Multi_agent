const jdForm = document.getElementById("jd-form");
const jdMessage = document.getElementById("message");
const jdResult = document.getElementById("result");

function jdText(parent, tag, value) {
  const node = document.createElement(tag);
  node.textContent = value ?? "";
  parent.append(node);
}

jdForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  jdMessage.textContent = "Analyzing from your assessment profile…";
  jdResult.classList.add("hidden");
  const values = Object.fromEntries(new FormData(jdForm));
  try {
    const response = await fetch("/phase2/jd/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
    jdResult.replaceChildren();
    jdText(jdResult, "h2", body.role || "Job match");
    jdText(jdResult, "p", body.fit === null ? "Not enough assessment data for a fit percentage." : `${body.fit}% fit based on ${body.skills_used} tracked skills.`);
    jdText(jdResult, "p", `Required skills found: ${body.required_skills.join(", ") || "None identified"}`);
    jdText(jdResult, "p", `Strengths: ${body.strengths.join(", ") || "None identified"}`);
    jdText(jdResult, "p", `Gaps: ${body.gaps.join(", ") || "None identified"}`);
    jdText(jdResult, "h3", "Suggested next steps");
    for (const step of body.roadmap) jdText(jdResult, "p", `• ${step}`);
    jdText(jdResult, "small", body.message);
    jdResult.classList.remove("hidden");
    jdMessage.textContent = "Analysis complete.";
  } catch (error) {
    jdMessage.textContent = error.message;
    jdMessage.classList.add("error");
  }
});
