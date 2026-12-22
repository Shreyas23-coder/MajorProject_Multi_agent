const jobsMessage = document.getElementById("message");
const jobsRoot = document.getElementById("jobs");

function add(tag, text, parent, className = "") {
  const node = document.createElement(tag);
  node.textContent = text ?? "";
  if (className) node.className = className;
  parent.append(node);
  return node;
}

function addSkillTags(parent, skills, emptyText, label, tone, prefix) {
  const group = document.createElement("div");
  group.className = "job-tags";
  group.setAttribute("aria-label", label);
  const values = Array.isArray(skills) && skills.length ? skills : [emptyText];
  for (const value of values) {
    add("span", `${skills?.length ? prefix : ""}${value}`, group, `skill-chip ${skills?.length ? tone : "neutral"}`);
  }
  parent.append(group);
}

document.getElementById("find-jobs").addEventListener("click", async () => {
  jobsMessage.textContent = "Searching…";
  jobsRoot.replaceChildren();
  try {
    const response = await fetch("/phase2/jobs/find", { method: "POST" });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
    jobsMessage.textContent = body.banner || `${body.jobs.length} matching jobs · ${body.cache_hits} cached searches`;
    jobsMessage.classList.toggle("sample-banner", Boolean(body.sample_data));
    if (body.attribution) document.getElementById("attribution").textContent = body.attribution;
    for (const job of body.jobs) {
      const card = document.createElement("article");
      card.className = "panel question-card job-card";
      if (job.sample_data) add("span", "SAMPLE · NOT LIVE", card, "badge sample-label");
      add("h2", job.title, card, "job-title");
      add("p", `${job.company || "Company not listed"} · ${job.location || "Location not listed"}`, card, "job-company");
      add("p", job.fit === null ? "Not yet assessed" : `${job.fit}% fit`, card, `badge job-fit ${job.fit === null ? "unscored" : "scored"}`);
      addSkillTags(card, job.matched_skills, "No scored strengths yet", "Strengths", "positive", "✓ ");
      addSkillTags(card, job.missing_skills, "No scored gaps yet", "Skills to build", "negative", "− ");
      add("p", job.snippet, card, "job-details");
      if (job.url) {
        const link = add("a", job.sample_data ? "Sample listing" : "View job on Adzuna", card);
        link.href = job.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      jobsRoot.append(card);
    }
  } catch (error) {
    jobsMessage.textContent = error.message;
    jobsMessage.classList.add("error");
  }
});
