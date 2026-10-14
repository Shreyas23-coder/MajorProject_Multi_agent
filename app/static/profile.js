const messageNode = document.getElementById("message");

function drawRadar(skills) {
  const canvas = document.getElementById("radar");
  const context = canvas.getContext("2d");
  const entries = Object.entries(skills).filter(([, value]) => value.score !== null);
  context.clearRect(0, 0, canvas.width, canvas.height);
  if (entries.length < 3) {
    context.fillStyle = "#5b667a";
    context.font = "16px Segoe UI";
    context.fillText("Complete assessments in at least three skills to see the radar chart.", 16, 32);
    return;
  }
  const cx = canvas.width / 2;
  const cy = canvas.height / 2;
  const radius = Math.min(canvas.width, canvas.height) * 0.33;
  const angle = (index) => -Math.PI / 2 + (2 * Math.PI * index) / entries.length;
  context.strokeStyle = "#dce2eb";
  for (const scale of [0.25, 0.5, 0.75, 1]) {
    context.beginPath();
    entries.forEach(([,], index) => {
      const x = cx + Math.cos(angle(index)) * radius * scale;
      const y = cy + Math.sin(angle(index)) * radius * scale;
      if (index === 0) context.moveTo(x, y); else context.lineTo(x, y);
    });
    context.closePath();
    context.stroke();
  }
  context.beginPath();
  entries.forEach(([, value], index) => {
    const x = cx + Math.cos(angle(index)) * radius * Number(value.score) / 100;
    const y = cy + Math.sin(angle(index)) * radius * Number(value.score) / 100;
    if (index === 0) context.moveTo(x, y); else context.lineTo(x, y);
  });
  context.closePath();
  context.fillStyle = "#3159d933";
  context.strokeStyle = "#3159d9";
  context.lineWidth = 2;
  context.fill();
  context.stroke();
  context.fillStyle = "#172033";
  context.font = "12px Segoe UI";
  entries.forEach(([name], index) => {
    const x = cx + Math.cos(angle(index)) * (radius + 24);
    const y = cy + Math.sin(angle(index)) * (radius + 24);
    context.textAlign = x < cx - 8 ? "right" : x > cx + 8 ? "left" : "center";
    context.fillText(name, x, y);
  });
}

(async () => {
  try {
    const response = await fetch("/phase2/profile");
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Sign in to view your profile.");
    drawRadar(body.skills);
    const visibilityButton = document.getElementById("visibility-toggle");
    if (visibilityButton) {
      visibilityButton.textContent = body.recruiter_visible ? "Turn off recruiter visibility" : "Allow recruiters to view my profile";
      visibilityButton.addEventListener("click", async () => {
        const next = !body.recruiter_visible;
        const update = await fetch("/phase2/recruiter-visibility", {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ visible: next }),
        });
        if (!update.ok) throw new Error("Could not update recruiter visibility.");
        body.recruiter_visible = next;
        visibilityButton.textContent = next ? "Turn off recruiter visibility" : "Allow recruiters to view my profile";
        messageNode.textContent = next ? "Recruiters can now see your profile." : "Your profile is hidden from recruiters.";
      });
    }
    const root = document.getElementById("skills");
    for (const [skill, result] of Object.entries(body.skills)) {
      const row = document.createElement("p");
      const score = result.score === null ? "Not enough data" : `${Math.round(result.score)} / 100`;
      row.textContent = `${skill}: ${score} · ${result.level} · ${result.confidence} confidence (${result.n} questions)`;
      root.append(row);
    }
    document.getElementById("weak-topics").textContent = body.weak_topics.join(", ") || "No topic data yet.";
    document.getElementById("strong-topics").textContent = body.strong_topics.join(", ") || "No topic data yet.";
  } catch (error) {
    messageNode.textContent = error.message;
    messageNode.classList.add("error");
  }
})();
