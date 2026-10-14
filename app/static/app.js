const byId = (id) => document.getElementById(id);

function showMessage(message, isError = false) {
  const node = byId("message");
  if (!node) return;
  node.textContent = message;
  node.classList.toggle("error", isError);
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}

async function refreshSession() {
  try {
    const user = await requestJson("/auth/me");
    byId("auth-panel")?.classList.add("hidden");
    byId("signed-in")?.classList.remove("hidden");
    byId("logout")?.classList.remove("hidden");
    const welcome = byId("welcome");
    if (welcome) welcome.textContent = `Welcome, ${user.name}`;
  } catch {
    byId("auth-panel")?.classList.remove("hidden");
    byId("signed-in")?.classList.add("hidden");
  }
}

byId("login-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(event.currentTarget));
  try {
    await requestJson("/auth/login", { method: "POST", body: JSON.stringify(values) });
    showMessage("Signed in.");
    await refreshSession();
  } catch (error) {
    showMessage(error.message, true);
  }
});

byId("register-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(event.currentTarget));
  values.email ||= null;
  values.usn ||= null;
  try {
    await requestJson("/auth/register", { method: "POST", body: JSON.stringify(values) });
    showMessage("Account created and signed in.");
    await refreshSession();
  } catch (error) {
    showMessage(error.message, true);
  }
});

byId("logout")?.addEventListener("click", async () => {
  try {
    await requestJson("/auth/logout", { method: "POST" });
    showMessage("Signed out.");
    await refreshSession();
  } catch (error) {
    showMessage(error.message, true);
  }
});

refreshSession();
