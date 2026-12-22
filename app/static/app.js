"use strict";

(() => {
  const SVG = "http://www.w3.org/2000/svg";
  const SKILL_ORDER = ["DSA", "DBMS", "OS", "Networks", "Aptitude", "JavaScript", "React", "Backend", "Cloud", "AI", "Coding"];
  const ICON_PATHS = {
    logo: '<path d="M3.5 6.2c3.2-1.2 6.1-.8 8.5 1.3v11.7c-2.4-2-5.3-2.5-8.5-1.3z"/><path d="M20.5 6.2c-3.2-1.2-6.1-.8-8.5 1.3v11.7c2.4-2 5.3-2.5 8.5-1.3z"/><path d="M12 7.5v11.7"/><path d="m13.9 10.8 2-1.2-.5 2.3-2 1.2z"/>',
    book: '<path d="M4 5.5c3.5-1.4 6.3-.8 8 1.2v12c-1.7-2-4.5-2.6-8-1.2z"/><path d="M20 5.5c-3.5-1.4-6.3-.8-8 1.2v12c1.7-2 4.5-2.6 8-1.2z"/><path d="M12 7v12"/>',
    spark: '<path d="m12 2 1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8z"/><path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>',
    arrow: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    document: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v5h5M10 13h5M10 17h5"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/>',
    bookmark: '<path d="M6 4h12v17l-6-4-6 4z"/>',
    pin: '<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
    chevron: '<path d="m7 10 5 5 5-5"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    close: '<path d="m6 6 12 12M18 6 6 18"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c.8-4 3.5-6 8-6s7.2 2 8 6"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 13v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h6"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    compass: '<circle cx="12" cy="12" r="9"/><path d="m15.7 8.3-2.4 5-5 2.4 2.4-5z"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>'
  };

  function icon(name, className) {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.6");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    if (className) svg.setAttribute("class", className);
    svg.innerHTML = ICON_PATHS[name] || ICON_PATHS.spark;
    return svg;
  }

  async function api(path, options) {
    const settings = options || {};
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), settings.timeout || 15000);
    const headers = Object.assign({ Accept: "application/json" }, settings.headers || {});
    if (settings.body !== undefined && settings.body !== null) {
      headers["Content-Type"] = headers["Content-Type"] || "application/json";
    }
    try {
      const response = await fetch(path, {
        method: settings.method || "GET",
        body: settings.body,
        headers,
        credentials: "same-origin",
        signal: controller.signal
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = data && (data.detail || data.message);
        return { ok: false, status: response.status, message: detail || "The request could not be completed.", data };
      }
      return { ok: true, status: response.status, data };
    } catch (error) {
      const message = error && error.name === "AbortError"
        ? "That took too long. Please try again."
        : "Could not reach VTU Compass. Check that the local app is running.";
      return { ok: false, status: 0, message, data: null };
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function levelFor(score) {
    if (score === null || score === undefined || score === "") return "Not enough data";
    const value = Number(score);
    if (!Number.isFinite(value)) return "Not enough data";
    if (value >= 70) return "Strong";
    if (value >= 40) return "Intermediate";
    return "Beginner";
  }

  function makeSvg(tag, attrs) {
    const node = document.createElementNS(SVG, tag);
    Object.entries(attrs || {}).forEach(([key, value]) => node.setAttribute(key, String(value)));
    return node;
  }

  function renderRing(container, rawPercent, options) {
    if (!container) return;
    const opts = options || {};
    const value = rawPercent === null || rawPercent === undefined ? null : Math.max(0, Math.min(100, Number(rawPercent)));
    container.replaceChildren();
    const svg = makeSvg("svg", { viewBox: "0 0 100 100", class: "vc-ring", role: "img", "aria-label": opts.label || (value === null ? "Score not available" : value + "% overall score") });
    const track = makeSvg("circle", { cx: 50, cy: 50, r: 40, class: "vc-ring-track" });
    const progress = makeSvg("circle", { cx: 50, cy: 50, r: 40, class: "vc-ring-progress", "stroke-dasharray": "251.33", "stroke-dashoffset": value === null ? "251.33" : String(251.33 * (1 - value / 100)), transform: "rotate(-90 50 50)" });
    const text = makeSvg("text", { x: 50, y: opts.compact ? 54 : 49, class: "vc-ring-value", "text-anchor": "middle" });
    text.textContent = value === null ? "—" : Math.round(value) + "%";
    svg.append(track, progress, text);
    if (opts.caption) {
      const caption = makeSvg("text", { x: 50, y: 64, class: "vc-ring-caption", "text-anchor": "middle" });
      caption.textContent = opts.caption;
      svg.append(caption);
    }
    container.append(svg);
  }

  function readScore(skills, name) {
    const item = skills && skills[name];
    if (item === null || item === undefined) return null;
    const value = typeof item === "object" ? item.score : item;
    if (value === null || value === undefined || value === "") return null;
    const number = Number(value);
    return Number.isFinite(number) ? Math.max(0, Math.min(100, number)) : null;
  }

  function renderRadar(container, skills) {
    if (!container) return;
    container.replaceChildren();
    const width = 560;
    const height = 500;
    const cx = 280;
    const cy = 244;
    const radius = 158;
    const angleAt = (index) => -Math.PI / 2 + (Math.PI * 2 * index) / SKILL_ORDER.length;
    const points = (scale) => SKILL_ORDER.map((_, index) => {
      const angle = angleAt(index);
      return [cx + Math.cos(angle) * radius * scale, cy + Math.sin(angle) * radius * scale];
    });
    const radial = (score, index) => {
      const angle = angleAt(index);
      const scaled = radius * (score || 0) / 100;
      return [cx + Math.cos(angle) * scaled, cy + Math.sin(angle) * scaled];
    };
    const label = SKILL_ORDER.map((name) => name + " " + (readScore(skills, name) === null ? "not assessed" : Math.round(readScore(skills, name)))).join(", ");
    const svg = makeSvg("svg", { viewBox: "0 0 " + width + " " + height, class: "vc-radar", role: "img", "aria-label": "Skill radar. " + label });
    const defs = makeSvg("defs");
    const gradient = makeSvg("linearGradient", { id: "vc-radar-gradient", x1: "0%", y1: "0%", x2: "100%", y2: "100%" });
    const stopA = makeSvg("stop", { offset: "0%", "stop-color": "#1f4fe0" });
    const stopB = makeSvg("stop", { offset: "100%", "stop-color": "#22d3ee" });
    gradient.append(stopA, stopB);
    defs.append(gradient);
    svg.append(defs);
    [20, 40, 60, 80, 100].forEach((score) => {
      const ring = makeSvg("polygon", {
        points: points(score / 100).map((point) => point.join(",")).join(" "),
        class: score === 60 ? "vc-radar-grid vc-radar-target" : "vc-radar-grid"
      });
      svg.append(ring);
    });
    SKILL_ORDER.forEach((name, index) => {
      const edge = radial(100, index);
      svg.append(makeSvg("line", { x1: cx, y1: cy, x2: edge[0], y2: edge[1], class: "vc-radar-spoke" }));
    });
    const polygonPoints = SKILL_ORDER.map((name, index) => radial(readScore(skills, name), index).join(",")).join(" ");
    svg.append(makeSvg("polygon", { points: polygonPoints, class: "vc-radar-area" }));
    SKILL_ORDER.forEach((name, index) => {
      const score = readScore(skills, name);
      const point = radial(score, index);
      svg.append(makeSvg("circle", {
        cx: point[0],
        cy: point[1],
        r: score === null ? 4 : 4.5,
        class: score === null ? "vc-radar-point is-empty" : "vc-radar-point"
      }));
      const angle = angleAt(index);
      const lx = cx + Math.cos(angle) * (radius + 24);
      const ly = cy + Math.sin(angle) * (radius + 24);
      const text = makeSvg("text", { x: lx, y: ly + 4, class: "vc-radar-label" + (score === null ? " is-empty" : ""), "text-anchor": Math.abs(lx - cx) < 16 ? "middle" : (lx < cx ? "end" : "start") });
      text.textContent = name;
      svg.append(text);
    });
    container.append(svg);
    const table = document.createElement("table");
    table.className = "vc-visually-hidden";
    const caption = document.createElement("caption");
    caption.textContent = "Skill radar scores";
    table.append(caption);
    const body = document.createElement("tbody");
    SKILL_ORDER.forEach((name) => {
      const row = document.createElement("tr");
      const key = document.createElement("th");
      const value = document.createElement("td");
      key.scope = "row";
      key.textContent = name;
      const score = readScore(skills, name);
      value.textContent = score === null ? "Not assessed" : String(Math.round(score));
      row.append(key, value);
      body.append(row);
    });
    table.append(body);
    container.append(table);
  }

  function toast(message, kind) {
    let region = document.getElementById("vc-toast-region");
    if (!region) {
      region = document.createElement("div");
      region.id = "vc-toast-region";
      region.className = "vc-toast-region";
      region.setAttribute("aria-live", "polite");
      region.setAttribute("aria-atomic", "true");
      document.body.append(region);
    }
    const item = document.createElement("div");
    item.className = "vc-toast" + (kind === "error" ? " is-error" : "");
    item.textContent = message;
    region.append(item);
    window.setTimeout(() => item.remove(), 4200);
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function relativeTime(raw) {
    const date = new Date(raw);
    if (Number.isNaN(date.getTime())) return "recently";
    const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
    if (seconds < 60) return "just now";
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return minutes + " min ago";
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return hours + " hr ago";
    const days = Math.floor(hours / 24);
    return days + (days === 1 ? " day ago" : " days ago");
  }

  function initials(name) {
    return String(name || "Student").trim().split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase() || "ST";
  }

  function injectNav(activeKey, user) {
    const root = document.getElementById("nav-root");
    if (!root) return;
    root.replaceChildren();
    const header = document.createElement("header");
    header.className = "vc-header";
    const nav = document.createElement("div");
    nav.className = "vc-nav";
    const brand = document.createElement("a");
    brand.className = "vc-brand";
    brand.href = "/static/index.html";
    brand.append(icon("logo", "vc-brand-icon"));
    const brandText = document.createElement("span");
    brandText.textContent = "VTU Compass";
    brand.append(brandText);
    nav.append(brand);
    const links = document.createElement("nav");
    links.className = "vc-nav-links";
    links.setAttribute("aria-label", "Main navigation");
    const isRecruiter = user && user.role === "recruiter";
    const currentKey = activeKey === "profile" && window.location.hash === "#skills" ? "progress" : activeKey;
    const navItems = isRecruiter
      ? [["recruiter", "Recruiter", "/static/recruiter.html"]]
      : [
        ["ask", "Ask", "/static/ask.html"],
        ["exams", "Exams", "/static/exams.html"],
        ["profile", "Profile", "/static/profile.html"],
        ["jobs", "Jobs", "/static/jobs.html"],
        ["progress", "Progress", "/static/profile.html#skills"]
      ];
    navItems.forEach(([key, text, href]) => {
      const link = document.createElement("a");
      link.href = href;
      link.textContent = text;
      if (currentKey === key) link.setAttribute("aria-current", "page");
      links.append(link);
    });
    nav.append(links);
    const account = document.createElement("div");
    account.className = "vc-account";
    const menuButton = document.createElement("button");
    menuButton.type = "button";
    menuButton.className = "vc-avatar-button";
    menuButton.setAttribute("aria-haspopup", "true");
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.setAttribute("aria-label", "Account menu");
    const avatar = document.createElement("span");
    avatar.className = "vc-avatar";
    avatar.textContent = initials(user && user.name);
    menuButton.append(avatar, icon("chevron", "vc-chevron"));
    const menu = document.createElement("div");
    menu.className = "vc-account-menu";
    menu.hidden = true;
    const profileLink = document.createElement("a");
    profileLink.href = isRecruiter ? "/static/recruiter.html" : "/static/profile.html";
    profileLink.textContent = isRecruiter ? "Recruiter workspace" : "Profile";
    if (!isRecruiter) {
      const historyLink = document.createElement("a");
      historyLink.href = "/static/history.html";
      historyLink.textContent = "History";
      menu.append(profileLink, historyLink);
    } else {
      menu.append(profileLink);
    }
    if (user && user.role === "admin") {
      const recruiterLink = document.createElement("a");
      recruiterLink.href = "/static/recruiter.html";
      recruiterLink.textContent = "Recruiter view";
      menu.append(recruiterLink);
    }
    const logout = document.createElement("button");
    logout.type = "button";
    logout.textContent = "Log out";
    logout.addEventListener("click", async () => {
      const result = await api("/auth/logout", { method: "POST" });
      if (result.ok) window.location.href = "/static/login.html";
      else toast(result.message, "error");
    });
    menu.append(logout);
    menuButton.addEventListener("click", () => {
      const expanded = menuButton.getAttribute("aria-expanded") === "true";
      menuButton.setAttribute("aria-expanded", String(!expanded));
      menu.hidden = expanded;
    });
    account.append(menuButton, menu);
    nav.append(account);
    const mobile = document.createElement("button");
    mobile.type = "button";
    mobile.className = "vc-mobile-toggle";
    mobile.setAttribute("aria-label", "Open navigation");
    mobile.setAttribute("aria-expanded", "false");
    mobile.append(icon("menu"));
    mobile.addEventListener("click", () => {
      const open = mobile.getAttribute("aria-expanded") === "true";
      mobile.setAttribute("aria-expanded", String(!open));
      mobile.setAttribute("aria-label", open ? "Open navigation" : "Close navigation");
      header.classList.toggle("is-nav-open", !open);
      mobile.replaceChildren(icon(open ? "menu" : "close"));
    });
    nav.append(mobile);
    header.append(nav);
    root.append(header);
  }

  function revealOnScroll() {
    const nodes = document.querySelectorAll(".vc-reveal");
    if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      nodes.forEach((node) => node.classList.add("is-visible"));
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });
    nodes.forEach((node) => observer.observe(node));
  }

  window.VTUCompass = {
    api,
    icon,
    levelFor,
    renderRing,
    renderRadar,
    readScore,
    toast,
    escapeHtml,
    relativeTime,
    initials,
    injectNav,
    revealOnScroll,
    skillOrder: SKILL_ORDER
  };
})();
