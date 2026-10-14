const jobsMessage = document.getElementById("message");
const jobsRoot = document.getElementById("jobs");

function add(tag, text, parent, className = "") {
  const node = document.createElement(tag);
  node.textContent = text ?? "";
  if (className) node.className = className;
  parent.append(node);
  return node;
}

document.getElementById("find-jobs").addEventListener("click", async () => {
  jobsMessage.textContent = "Searching…";
  jobsRoot.replaceChildren();
  try {
    const response = await fetch("/phase2/jobs/find", { method: "POST" });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
    jobsMessage.textContent = body.banner || `${body.jobs.length} matching jobs · ${body.cache_hits} cached searches`;
    for (const job of body.jobs) {
      const card = document.createElement("article");
      card.className = "panel question-card";
      add("h2", job.title, card);
      add("p", `${job.company || "Company not listed"} · ${job.location || "Location not listed"}`, card);
      add("p", `${job.fit}% fit · ${job.role_guess} · ${job.group}`, card, "badge");
      add("p", `Strengths: ${job.matched_skills.join(", ") || "None identified"}`, card);
      add("p", `Skills to build: ${job.missing_skills.join(", ") || "None identified"}`, card);
      add("p", job.snippet, card);
      if (job.url) {
        const link = add("a", "View job on Adzuna", card);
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
