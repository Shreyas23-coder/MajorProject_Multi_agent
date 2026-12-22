const messageNode = document.getElementById("message");

function drawRadar(skills) {
  const canvas = document.getElementById("radar");
  const context = canvas.getContext("2d");
  const entries = Object.entries(skills).filter(([, value]) => value.score !== null);
  context.clearRect(0, 0, canvas.width, canvas.height);
  if (entries.length < 3) {
    const names = Object.keys(skills);
    const cx = canvas.width / 2;
    const cy = canvas.height / 2;
    const radius = Math.min(canvas.width, canvas.height) * 0.32;
    const angle = (index) => -Math.PI / 2 + (2 * Math.PI * index) / names.length;
    context.strokeStyle = "#d9e6f4";
    context.lineWidth = 1;
    for (const scale of [0.25, 0.5, 0.75, 1]) {
      context.beginPath();
      names.forEach((_, index) => {
        const x = cx + Math.cos(angle(index)) * radius * scale;
        const y = cy + Math.sin(angle(index)) * radius * scale;
        if (index === 0) context.moveTo(x, y); else context.lineTo(x, y);
      });
      context.closePath();
      context.stroke();
    }
    names.forEach((name, index) => {
      const x = cx + Math.cos(angle(index)) * radius;
      const y = cy + Math.sin(angle(index)) * radius;
      context.beginPath();
      context.moveTo(cx, cy);
      context.lineTo(x, y);
      context.stroke();
      const labelX = cx + Math.cos(angle(index)) * (radius + 22);
      const labelY = cy + Math.sin(angle(index)) * (radius + 22);
      context.fillStyle = "#748197";
      context.font = "12px Segoe UI";
      context.textAlign = labelX < cx - 8 ? "right" : labelX > cx + 8 ? "left" : "center";
      context.fillText(name, labelX, labelY);
    });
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
  entries.forEach(([,], index) => {
    context.beginPath();
    context.moveTo(cx, cy);
    context.lineTo(cx + Math.cos(angle(index)) * radius, cy + Math.sin(angle(index)) * radius);
    context.stroke();
  });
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
    const [response, identityResponse] = await Promise.all([fetch("/phase2/profile"), fetch("/auth/me")]);
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Sign in to view your profile.");
    const identity = identityResponse.ok ? await identityResponse.json().catch(() => ({})) : {};
    const name = String(identity.name || "").trim();
    if (name) document.getElementById("profile-name").textContent = name;
    const meta = body.semester ? `Semester ${body.semester} · Skill progress from assessments` : "Skill progress from submitted assessments";
    document.getElementById("profile-meta").textContent = meta;
    const initials = name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
    if (initials) document.querySelectorAll(".avatar").forEach((avatar) => { avatar.textContent = initials; });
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
      const row = document.createElement("div");
      row.className = "skill-row";
      const label = document.createElement("span");
      label.className = "skill-name";
      label.textContent = skill;
      const meter = document.createElement("span");
      meter.className = "skill-meter";
      meter.setAttribute("role", "meter");
      meter.setAttribute("aria-label", `${skill} score`);
      meter.setAttribute("aria-valuemin", "0");
      meter.setAttribute("aria-valuemax", "100");
      const fill = document.createElement("span");
      const score = result.score === null ? null : Math.max(0, Math.min(100, Number(result.score)));
      fill.style.width = `${score ?? 0}%`;
      meter.setAttribute("aria-valuenow", String(score ?? 0));
      meter.append(fill);
      const value = document.createElement("span");
      value.className = "skill-value";
      value.textContent = score === null ? "Not yet assessed" : `${Math.round(score)} · ${result.level}`;
      row.append(label, meter, value);
      root.append(row);
    }
    document.getElementById("weak-topics").textContent = body.weak_topics.join(", ") || "No topic data yet.";
    document.getElementById("strong-topics").textContent = body.strong_topics.join(", ") || "No topic data yet.";
  } catch (error) {
    messageNode.textContent = error.message;
    messageNode.classList.add("error");
  }
})();
