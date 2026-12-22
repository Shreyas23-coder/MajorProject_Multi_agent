"use strict";

(() => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const loginMessage = document.getElementById("login-message");
  const registerMessage = document.getElementById("register-message");
  const loginButton = document.getElementById("login-submit");
  let selectedRole = "student";

  const setMessage = (node, text, error) => {
    node.textContent = text || "";
    node.classList.toggle("is-error", Boolean(error));
  };

  ["login-brand-icon", "preview-notes-icon", "preview-skills-icon", "preview-career-icon"].forEach((id, index) => {
    const node = document.getElementById(id);
    if (node) node.append(ui.icon(index === 0 ? "logo" : index === 1 ? "document" : index === 2 ? "spark" : "target"));
  });

  const savedIdentifier = localStorage.getItem("vc_remembered_identifier");
  if (savedIdentifier) {
    document.getElementById("identifier").value = savedIdentifier;
    document.getElementById("remember-identifier").checked = true;
  }

  document.querySelectorAll("[data-role-choice]").forEach((button) => {
    button.addEventListener("click", () => {
      selectedRole = button.dataset.roleChoice;
      document.querySelectorAll("[data-role-choice]").forEach((item) => {
        const active = item === button;
        item.classList.toggle("is-selected", active);
        item.setAttribute("aria-pressed", String(active));
      });
      loginButton.firstChild.textContent = "Sign in as " + (selectedRole === "recruiter" ? "Recruiter " : "Student ");
      registerMessage.textContent = selectedRole === "recruiter" ? "Recruiter accounts are provided by the project administrator." : "";
    });
  });

  document.getElementById("show-register").addEventListener("click", () => {
    loginForm.hidden = true;
    registerForm.hidden = false;
    document.getElementById("auth-heading").textContent = "Create your account";
    document.getElementById("auth-subtitle").textContent = "Start building your learning and career profile.";
    setMessage(loginMessage, "", false);
    if (selectedRole === "recruiter") setMessage(registerMessage, "Recruiter accounts are provided by the project administrator.", true);
  });
  document.getElementById("show-login").addEventListener("click", () => {
    registerForm.hidden = true;
    loginForm.hidden = false;
    document.getElementById("auth-heading").textContent = "Welcome back";
    document.getElementById("auth-subtitle").textContent = "Sign in to continue your learning journey.";
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setMessage(loginMessage, "", false);
    const values = Object.fromEntries(new FormData(loginForm));
    loginButton.disabled = true;
    loginButton.firstChild.textContent = "Signing in… ";
    const result = await ui.api("/auth/login", { method: "POST", body: JSON.stringify(values) });
    loginButton.disabled = false;
    loginButton.firstChild.textContent = "Sign in as " + (selectedRole === "recruiter" ? "Recruiter " : "Student ");
    if (!result.ok) {
      setMessage(loginMessage, result.message, true);
      return;
    }
    const user = result.data || {};
    if (document.getElementById("remember-identifier").checked) localStorage.setItem("vc_remembered_identifier", values.identifier);
    else localStorage.removeItem("vc_remembered_identifier");
    if (selectedRole !== user.role) {
      await ui.api("/auth/logout", { method: "POST" });
      setMessage(loginMessage, "That account is registered as a " + (user.role || "different") + " account. Select the matching account type and try again.", true);
      return;
    }
    window.location.href = user.role === "recruiter" ? "/static/recruiter.html" : "/static/index.html";
  });

  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setMessage(registerMessage, "", false);
    if (selectedRole === "recruiter") {
      setMessage(registerMessage, "Recruiter accounts are provided by the project administrator.", true);
      return;
    }
    const values = Object.fromEntries(new FormData(registerForm));
    values.email = values.email || null;
    values.usn = values.usn || null;
    if (!values.email && !values.usn) {
      setMessage(registerMessage, "Enter a USN or an email address.", true);
      return;
    }
    const button = document.getElementById("register-submit");
    button.disabled = true;
    const result = await ui.api("/auth/register", { method: "POST", body: JSON.stringify(values) });
    button.disabled = false;
    if (!result.ok) {
      setMessage(registerMessage, result.message, true);
      return;
    }
    window.location.href = "/static/index.html";
  });

  (async () => {
    if (new URLSearchParams(window.location.search).get("demo") === "1") return;
    const result = await ui.api("/auth/me");
    if (!result.ok) return;
    const user = result.data || {};
    window.location.href = user.role === "recruiter" ? "/static/recruiter.html" : "/static/index.html";
  })();
})();
