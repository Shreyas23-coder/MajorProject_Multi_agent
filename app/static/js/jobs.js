"use strict";

(() => {
  const ui = window.VTUCompass;
  if (!ui) return;
  const demoMode = new URLSearchParams(window.location.search).get("demo") === "1";
  const demo = window.VC_DEMO_DATA;
  const byId = (id) => document.getElementById(id);
  const refreshButtons = Array.from(document.querySelectorAll("#refresh-jobs, [data-refresh]"));
  function sessionValue(key, fallback) {
    try { return sessionStorage.getItem(key) || fallback; } catch (_) { return fallback; }
  }
  function saveSessionValue(key, value) {
    try { sessionStorage.setItem(key, String(value)); } catch (_) {}
  }
  function removeSessionValue(key) {
    try { sessionStorage.removeItem(key); } catch (_) {}
  }
  let sourceMode = sessionValue("vc_jobs_source_mode", "all");
  if (sourceMode !== "credible" && sourceMode !== "all") sourceMode = "all";
  let currentResponse = null;
  let visibleLimit = 10;
  let inFlight = false;
  let lastUpdatedAt = null;

  function normalizeJobsResponse(json) {
    const data = json && typeof json === "object" ? json : {};
    const records = Array.isArray(data.jobs) ? data.jobs : [];
    const source = String(data.source || "live");
    const mode = String(data.mode || data.source_mode || sourceMode);
    const snapshotReason = data.snapshot_reason || null;
    const captureDate = data.capture_date || null;
    const sourcesAvailable = Array.isArray(data.sources_available) ? data.sources_available : [];
    const counts = data.counts && typeof data.counts === "object" ? data.counts : { credible: 0, all: records.length };
    const dropped = data.dropped && typeof data.dropped === "object" ? data.dropped : {};
    const hasRealSnapshotJobs = source === "snapshot" && records.some((job) =>
      job && !job.sample_data && job.source !== "sample" && (job.provider === "jsearch" || job.source === "jsearch")
    );
    const hasSampleListings = records.some((job) => job && (job.sample_data || job.source === "sample"));
    const sampleFallbackReason = ["no_key", "cap_reached", "provider_error", "demo_mode"].includes(snapshotReason);
    let banner = null;
    if (source === "snapshot") {
      if (data.banner) {
        banner = String(data.banner);
      } else if (hasRealSnapshotJobs) {
        banner = "Saved real results captured on " + (captureDate || "date unavailable") + ". Match scores are calculated live for your profile.";
      } else if (hasSampleListings || (sampleFallbackReason && data.sample_data)) {
        banner = "Sample listings, not live.";
      } else {
        banner = data.banner || null;
      }
    }
    const jobs = records.map((job, index) => {
      const fit = job.fit === null || job.fit === undefined || job.fit === "" ? null : Number(job.fit);
      const sample = Boolean(job.sample_data || job.source === "sample");
      return {
        id: String(job.external_id || job.id || "job-" + index),
        title: String(job.title || "Role title unavailable"),
        company: String(job.company || "Company not listed"),
        location: String(job.location || "Location not listed"),
        postedAt: job.posted_at || job.created || job.postedAt || null,
        postedDaysAgo: job.posted_days_ago !== null && job.posted_days_ago !== undefined && job.posted_days_ago !== ""
          ? Number(job.posted_days_ago)
          : null,
        ageBucket: String(job.age_bucket || ""),
        fit: Number.isFinite(fit) ? Math.max(0, Math.min(100, fit)) : null,
        matched: Array.isArray(job.matched_skills) ? job.matched_skills.map(String) : Array.isArray(job.matched) ? job.matched.map(String) : [],
        missing: Array.isArray(job.missing_skills) ? job.missing_skills.map(String) : Array.isArray(job.missing) ? job.missing.map(String) : [],
        whyFit: job.why_fit || job.whyFit || null,
        description: String(job.description || ""),
        snippet: job.snippet || "",
        url: job.url || "",
        publisher: String(job.publisher || (sample ? "VTU Compass sample" : "")),
        verifiedSource: String(job.verified_source || ""),
        matchedSources: Array.isArray(job.matched_sources) ? job.matched_sources.map(String) : [],
        sourceTrust: String(job.source_trust || "unverified"),
        trustWarning: Boolean(job.trust_warning),
        directEmployer: Boolean(job.direct_employer),
        fromSavedPool: Boolean(job.from_saved_pool),
        sample,
        group: job.group || null,
        searchRole: job.search_role || null
      };
    });
    return {
      topMatches: jobs.filter((job) => job.fit !== null && job.fit >= 60),
      stretchRoles: jobs.filter((job) => job.fit !== null && job.fit >= 40 && job.fit < 60),
      sampleJobs: jobs.filter((job) => job.fit === null && job.sample),
      allJobs: jobs,
      fromCache: Number(data.cache_hits || 0) > 0,
      cacheHits: Math.max(0, Number(data.cache_hits || 0)),
      fetchedAt: data.fetched_at || data.updated_at || null,
      notice: banner,
      roleNotice: data.notice || null,
      needsMoreExams: /at least four|four skills|more assessments/i.test(String(data.banner || "")),
      attribution: data.attribution || "Jobs via JSearch",
      searchedFor: data.searched_for || null,
      resultCount: Number.isFinite(Number(data.result_count)) ? Number(data.result_count) : jobs.length,
      targetMin: Number.isFinite(Number(data.target_min)) ? Number(data.target_min) : 10,
      shortfallReason: data.shortfall_reason || null,
      requestsUsed: Math.max(0, Number(data.requests_used || 0)),
      requestsLeftMonth: Number.isFinite(Number(data.requests_left_month)) ? Number(data.requests_left_month) : null,
      sourcesAvailable,
      sourceCount: Number.isFinite(Number(data.source_count)) ? Number(data.source_count) : 0,
      allCredibleCount: Number.isFinite(Number(data.all_credible_count)) ? Number(data.all_credible_count) : jobs.length,
      counts: { credible: Math.max(0, Number(counts.credible || 0)), all: Math.max(0, Number(counts.all || 0)) },
      dropped,
      switchHint: data.switch_hint || null,
      sampleData: Boolean(data.sample_data) || jobs.some((job) => job.sample),
      freshLabel: data.age_groups && data.age_groups[0] ? String(data.age_groups[0].label) : "Last 7 days",
      recentLabel: data.age_groups && data.age_groups[1] ? String(data.age_groups[1].label) : "8 to 15 days",
      olderLabel: data.age_groups && data.age_groups[2] ? String(data.age_groups[2].label) : "Older (16 to 30 days)",
      source,
      mode,
      snapshotReason,
      captureDate
    };
  }

  function add(parent, tag, text, className) {
    const node = document.createElement(tag);
    if (text !== null && text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    parent.append(node);
    return node;
  }

  function setNotice(text, kind, includePasteLink, includeExamLink) {
    const node = byId("jobs-notice");
    node.replaceChildren();
    node.className = "vc-jobs-notice" + (kind ? " is-" + kind : "");
    if (!text) return;
    node.append(document.createTextNode(String(text)));
    if (includePasteLink) {
      node.append(document.createTextNode(" "));
      const link = add(node, "a", "Paste a job description for a focused fit analysis.", "vc-text-link");
      link.href = "/static/paste_jd.html";
    }
    if (includeExamLink) {
      node.append(document.createTextNode(" "));
      const link = add(node, "a", "Practice exams.", "vc-text-link");
      link.href = "/static/exams.html";
    }
  }

  function safeHttpUrl(raw) {
    const text = String(raw || "").trim();
    if (!/^https?:\/\//i.test(text)) return "";
    try {
      const url = new URL(text);
      return url.protocol === "http:" || url.protocol === "https:" ? url.href : "";
    } catch (_) {
      return "";
    }
  }

  function setSavedCount() {
    const jobs = readSavedJobs();
    byId("saved-count").textContent = "Saved (" + jobs.length + ")";
  }

  function readSavedJobs() {
    try {
      const value = JSON.parse(localStorage.getItem("vc_saved_jobs") || "[]");
      return Array.isArray(value) ? value.filter((item) => item && item.id) : [];
    } catch (_) {
      return [];
    }
  }

  function saveJob(job) {
    const saved = readSavedJobs();
    if (!saved.some((item) => item.id === job.id)) {
      saved.unshift({ id: job.id, title: job.title, company: job.company, url: safeHttpUrl(job.url) });
      localStorage.setItem("vc_saved_jobs", JSON.stringify(saved.slice(0, 100)));
    }
    setSavedCount();
  }

  function removeSaved(id) {
    const saved = readSavedJobs().filter((item) => item.id !== id);
    localStorage.setItem("vc_saved_jobs", JSON.stringify(saved));
    setSavedCount();
    renderSavedList();
    if (currentResponse) renderJobs(currentResponse);
  }

  function renderSavedList() {
    const root = byId("saved-list");
    root.replaceChildren();
    const saved = readSavedJobs();
    if (!saved.length) {
      add(root, "p", "Saved jobs will appear here when you bookmark a role.", "vc-empty-inline");
      return;
    }
    saved.forEach((job) => {
      const card = add(root, "article", null, "vc-saved-item");
      add(card, "h3", job.title);
      add(card, "p", job.company || "Company not listed");
      const row = add(card, "div", null, "vc-saved-item-actions");
      if (safeHttpUrl(job.url)) {
        const link = add(row, "a", "View role");
        link.href = safeHttpUrl(job.url);
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
      const remove = add(row, "button", "Remove");
      remove.type = "button";
      remove.addEventListener("click", () => removeSaved(job.id));
    });
  }

  function isSaved(job) {
    return readSavedJobs().some((item) => item.id === job.id);
  }

  function renderTags(parent, values, kind, limit) {
    (values || []).slice(0, limit).forEach((value) => add(parent, "span", String(value), "vc-skill-chip " + kind));
  }

  function renderSourceMode() {
    document.querySelectorAll("[data-source-mode]").forEach((button) => {
      const selected = button.dataset.sourceMode === sourceMode;
      button.setAttribute("aria-pressed", String(selected));
    });
    const counts = currentResponse && currentResponse.counts ? currentResponse.counts : { credible: 0, all: 0 };
    byId("credible-source-count").textContent = String(Number(counts.credible) || 0);
    byId("all-source-count").textContent = String(Number(counts.all) || 0);
  }

  function shortfallMessage(reason) {
    const messages = {
      source_filter: "There are fewer matches in Credible only mode. Choose All sources to see more.",
      age_window: "There are fewer recent postings in this search. Try widening the location.",
      request_budget: "The search request limit was reached before enough results were found. Choose up to three roles and refresh again later.",
      market: "There are fewer recent jobs for this search. Try widening the location."
    };
    return messages[reason] || "There are fewer jobs available for this search. Try widening the location.";
  }

  function createJobCard(job, index, top) {
    const card = document.createElement("article");
    card.className = "vc-card vc-job-card vc-reveal" + (top ? " is-top-match" : "");
    if (job.sample) add(card, "span", "SAMPLE · NOT LIVE", "vc-job-sample");
    if (job.group === "Top matches" || job.group === "Stretch roles") {
      add(card, "span", job.group, "vc-job-match-label" + (job.group === "Top matches" ? " is-top" : " is-stretch"));
    }
    const head = add(card, "div", null, "vc-job-card-head");
    const copy = add(head, "div", null);
    add(copy, "h3", job.title);
    add(copy, "p", job.company, "vc-job-company");
    if (job.verifiedSource || job.publisher) add(copy, "p", "via " + (job.verifiedSource || job.publisher), "vc-job-publisher");
    if (job.directEmployer) add(copy, "span", "Direct from employer", "vc-job-direct-chip");
    else if (job.sourceTrust === "credible") add(copy, "span", "Credible source", "vc-job-trust-chip");
    else if (!job.sample) add(copy, "span", "Unverified publisher", "vc-job-trust-chip is-unverified");
    if (job.fromSavedPool) add(copy, "span", "From saved pool", "vc-job-pool-chip");
    const score = add(head, "div", null, "vc-job-score");
    if (job.fit !== null) ui.renderRing(score, job.fit, { compact: true, label: job.fit + "% fit for " + job.title });
    else add(score, "span", "Sample", "vc-mini-label");
    const meta = add(card, "div", null, "vc-job-meta");
    const location = add(meta, "span", null);
    location.append(ui.icon("pin"), document.createTextNode(job.location));
    if (job.postedAt) {
      const posted = add(meta, "span", null);
      const postedText = job.postedDaysAgo === null
        ? ui.relativeTime(job.postedAt)
        : "posted " + job.postedDaysAgo + " days ago";
      posted.append(ui.icon("clock"), document.createTextNode(postedText));
    }
    if (job.whyFit) add(card, "p", job.whyFit, "vc-job-why vc-job-why-fit");
    else if (job.snippet) add(card, "p", job.snippet, "vc-job-why vc-job-snippet");
    const chips = add(card, "div", null, "vc-job-tags");
    renderTags(chips, job.matched, "is-matched", 6);
    renderTags(chips, job.missing, "is-missing", 4);
    if (job.trustWarning) add(card, "span", "Check this link carefully", "vc-job-trust-warning");
    if (!job.matched.length && !job.missing.length && job.fit === null) add(chips, "span", "Not scored", "vc-skill-chip is-missing");
    const actions = add(card, "div", null, "vc-job-actions");
    const url = safeHttpUrl(job.url);
    if (job.sample) {
      const preview = add(actions, "span", "Demo preview", "vc-muted-small");
      preview.setAttribute("aria-label", "Sample job listing; no application link is available");
    } else if (url) {
      const apply = add(actions, "a", null, "vc-button vc-button-primary");
      apply.href = url;
      apply.target = "_blank";
      apply.rel = "noopener noreferrer";
      apply.append(document.createTextNode("Apply "));
      const arrow = document.createElement("span");
      arrow.className = "vc-arrow-chip";
      apply.append(arrow, ui.icon("external"));
    } else {
      const unavailable = add(actions, "span", "Apply link unavailable", "vc-muted-small");
      unavailable.setAttribute("aria-label", "No valid application link was returned");
    }
    const bookmark = add(actions, "button", null, "vc-icon-button" + (isSaved(job) ? " is-saved" : ""));
    bookmark.type = "button";
    bookmark.setAttribute("aria-label", isSaved(job) ? "Remove saved job" : "Save job");
    bookmark.append(ui.icon("bookmark"));
    bookmark.addEventListener("click", () => {
      if (isSaved(job)) removeSaved(job.id);
      else {
        saveJob(job);
        bookmark.classList.add("is-saved");
        bookmark.setAttribute("aria-label", "Remove saved job");
        ui.toast("Job saved to this browser.");
      }
    });
    return card;
  }

  function renderSkeletons() {
    const root = byId("top-matches");
    root.replaceChildren();
    byId("stretch-roles").replaceChildren();
    byId("older-jobs").replaceChildren();
    byId("older-section").hidden = true;
    for (let index = 0; index < 2; index += 1) {
      const card = add(root, "article", null, "vc-card vc-skeleton-card");
      for (let line = 0; line < 4; line += 1) add(card, "div", null, "vc-skeleton-line");
    }
    byId("jobs-empty").hidden = true;
    byId("jobs-results").hidden = false;
    const searchedFor = byId("searched-for");
    searchedFor.textContent = "";
    searchedFor.hidden = true;
    byId("stretch-section").hidden = false;
    byId("stretch-roles").replaceChildren();
    byId("fresh-count").textContent = "Searching…";
    byId("stretch-subtitle").textContent = "Searching…";
    byId("jobs-updated").textContent = "Searching your profile";
  }

  function renderJobs(normalized, updatedAt, preserveLimit) {
    currentResponse = normalized;
    sourceMode = normalized.mode === "credible" ? "credible" : "all";
    saveSessionValue("vc_jobs_source_mode", sourceMode);
    lastUpdatedAt = updatedAt || null;
    if (!preserveLimit) visibleLimit = 10;
    const all = normalized.allJobs.slice(0, 30);
    const visible = all.slice(0, visibleLimit);
    const allFreshJobs = all.filter((job) => job.ageBucket === normalized.freshLabel || (job.sample && !job.ageBucket));
    const allRecentJobs = all.filter((job) => job.ageBucket === normalized.recentLabel);
    const allOlderJobs = all.filter((job) => job.ageBucket === normalized.olderLabel);
    const freshJobs = visible.filter((job) => job.ageBucket === normalized.freshLabel || (job.sample && !job.ageBucket));
    const recentJobs = visible.filter((job) => job.ageBucket === normalized.recentLabel);
    const olderJobs = visible.filter((job) => job.ageBucket === normalized.olderLabel);
    const topRoot = byId("top-matches");
    const stretchRoot = byId("stretch-roles");
    const olderRoot = byId("older-jobs");
    topRoot.replaceChildren();
    stretchRoot.replaceChildren();
    olderRoot.replaceChildren();
    byId("jobs-empty").hidden = true;
    byId("jobs-results").hidden = false;
    byId("stretch-section").hidden = false;
    byId("fresh-heading").textContent = normalized.freshLabel;
    byId("stretch-heading").textContent = normalized.recentLabel;
    byId("fresh-count").textContent = allFreshJobs.length + (allFreshJobs.length === 1 ? " job" : " jobs");
    byId("stretch-subtitle").textContent = allRecentJobs.length + (allRecentJobs.length === 1 ? " job" : " jobs");
    byId("older-section").hidden = allOlderJobs.length === 0;
    byId("older-heading").textContent = normalized.olderLabel;
    byId("older-count").textContent = allOlderJobs.length + (allOlderJobs.length === 1 ? " job" : " jobs");
    renderSourceMode();
    const summaryNode = byId("jobs-summary");
    summaryNode.replaceChildren();
    const summarySentences = ["Showing " + normalized.resultCount + " job" + (normalized.resultCount === 1 ? "" : "s") + " from " + normalized.sourceCount + " source" + (normalized.sourceCount === 1 ? "" : "s") + "."];
    if (normalized.searchedFor) {
      const searchText = String(normalized.searchedFor).trim();
      summarySentences.push((/^searching for\b/i.test(searchText) ? searchText : "Searching for " + searchText).replace(/[.!?]*$/, "."));
    }
    if (normalized.requestsLeftMonth !== null) summarySentences.push("Live searches left this month: " + normalized.requestsLeftMonth + ".");
    const droppedParts = Object.entries(normalized.dropped || {})
      .filter((entry) => Number(entry[1]) > 0)
      .map((entry) => entry[0].replaceAll("_", " ") + " " + Number(entry[1]));
    summaryNode.append(document.createTextNode(summarySentences.join(" ")));
    if (droppedParts.length) {
      const details = document.createElement("details");
      details.className = "vc-jobs-summary-details";
      add(details, "summary", "Why some jobs were hidden");
      add(details, "span", "Filtered: " + droppedParts.join(", ") + ".");
      summaryNode.append(details);
    }
    const pooledCount = all.filter((job) => job.fromSavedPool).length;
    if (pooledCount) summaryNode.append(document.createTextNode(" " + pooledCount + " from the saved job pool."));
    if (normalized.switchHint && sourceMode === "credible") summaryNode.append(document.createTextNode(" " + normalized.switchHint));
    summaryNode.hidden = false;
    freshJobs.forEach((job, index) => topRoot.append(createJobCard(job, index, job.group === "Top matches")));
    recentJobs.forEach((job, index) => stretchRoot.append(createJobCard(job, index, job.group === "Top matches")));
    olderJobs.forEach((job, index) => olderRoot.append(createJobCard(job, index, job.group === "Top matches")));
    if (!freshJobs.length) {
      const empty = add(topRoot, "div", null, "vc-card vc-empty-inline");
      if (normalized.needsMoreExams) {
        add(empty, "strong", "Take a few more exams first.");
        add(empty, "p", "Matching needs scores in at least four skills.");
        const link = add(empty, "a", "Go to assessments →", "vc-text-link");
        link.href = "/static/exams.html";
      } else {
        empty.textContent = "No jobs in this date range.";
      }
    }
    if (!recentJobs.length) add(stretchRoot, "div", "No jobs in this date range.", "vc-card vc-empty-inline");
    const total = all.length;
    byId("show-more-jobs").hidden = total <= visibleLimit || visibleLimit >= 30;
    byId("jobs-updated").textContent = updatedAt ? "Last updated " + ui.relativeTime(updatedAt) : "Search complete";
    byId("jobs-footnote").textContent = normalized.sampleData
      ? "Sample listings are for demonstration only. They are not live vacancies."
      : "Recommendations use your server-side skill profile.";
    const attribution = document.querySelector(".vc-jobs-footer a");
    attribution.firstChild.textContent = normalized.attribution + " ";
    if (normalized.notice) {
      const lowData = normalized.needsMoreExams;
      const kind = normalized.sampleData ? "warning" : "success";
      setNotice(normalized.notice, kind, false, lowData);
      if (normalized.resultCount < normalized.targetMin) {
        const notice = byId("jobs-notice");
        notice.append(document.createElement("br"), document.createTextNode(shortfallMessage(normalized.shortfallReason)));
      }
    } else if (normalized.resultCount < normalized.targetMin) {
      setNotice(shortfallMessage(normalized.shortfallReason), "warning", false, normalized.needsMoreExams);
    } else {
      setNotice(null);
    }
    if (normalized.source === "snapshot" && normalized.roleNotice) {
      const notice = byId("jobs-notice");
      if (notice.textContent) notice.append(document.createElement("br"));
      notice.append(document.createTextNode(normalized.roleNotice));
    }
    ui.revealOnScroll();
  }

  function restoreLastResults() {
    try {
      const saved = JSON.parse(sessionStorage.getItem("vc_jobs_last") || "null");
      if (!saved || !saved.response) return false;
      renderJobs(normalizeJobsResponse(saved.response), saved.updatedAt || null);
      return true;
    } catch (_) {
      removeSessionValue("vc_jobs_last");
      return false;
    }
  }

  function openSaved() {
    byId("saved-backdrop").hidden = false;
    byId("saved-panel").classList.add("is-open");
    byId("saved-panel").setAttribute("aria-hidden", "false");
    renderSavedList();
  }

  function closeSaved() {
    byId("saved-backdrop").hidden = true;
    byId("saved-panel").classList.remove("is-open");
    byId("saved-panel").setAttribute("aria-hidden", "true");
  }

  async function refreshJobs(force, cacheOnly) {
    if (inFlight) return;
    const lastCall = Number(sessionValue("vc_jobs_last_request_at", "0"));
    const remaining = 5000 - (Date.now() - lastCall);
    if (!cacheOnly && !force && remaining > 0) {
      ui.toast("Please wait " + Math.ceil(remaining / 1000) + " seconds before refreshing again.");
      return;
    }
    inFlight = true;
    let result = null;
    try {
      refreshButtons.forEach((button) => {
        button.disabled = true;
        if (button.id === "refresh-jobs") {
          button.dataset.originalLabel = "Refresh jobs";
          if (button.firstChild) button.firstChild.textContent = "Finding jobs… ";
          const chip = button.querySelector(".vc-arrow-chip");
          if (chip) chip.classList.add("is-loading");
        }
      });
      document.querySelectorAll("[data-source-mode]").forEach((button) => { button.disabled = true; });
      if (!currentResponse) renderSkeletons();
      else setNotice("Looking for fresher matches based on your profile…", "warning", false);
      if (demoMode) {
        result = {
          ok: true,
          data: {
            jobs: demo.jobs,
            sample_data: true,
            source: "snapshot",
            snapshot_reason: "demo_mode",
            attribution: "Jobs via JSearch",
            banner: "Sample listings, not live.",
            cache_hits: 0
          }
        };
      } else {
        result = await ui.api("/phase2/jobs/find", {
          method: "POST",
          body: JSON.stringify({ source_mode: sourceMode, cache_only: Boolean(cacheOnly) }),
          timeout: 60000
        });
      }
    } catch (_) {
      result = {
        ok: false,
        status: 0,
        message: "Job search could not finish. Check the local app and try again."
      };
    } finally {
      if (!demoMode && !cacheOnly) {
        saveSessionValue("vc_jobs_last_request_at", Date.now());
      }
      inFlight = false;
      refreshButtons.forEach((button) => {
        button.disabled = false;
        if (button.id === "refresh-jobs") {
          if (button.firstChild) button.firstChild.textContent = "Refresh jobs ";
          const chip = button.querySelector(".vc-arrow-chip");
          if (chip) chip.classList.remove("is-loading");
        }
      });
      document.querySelectorAll("[data-source-mode]").forEach((button) => { button.disabled = demoMode; });
    }
    if (!result || !result.ok) {
      if (result && (result.status === 401 || result.status === 403)) {
        window.location.replace("/static/login.html");
        return;
      }
      const failureMessage = result && result.message
        ? result.message
        : "Job search is unavailable right now. Try again or paste a job description for a focused analysis.";
      setNotice(failureMessage, "warning", true);
      if (!currentResponse) {
        byId("jobs-results").hidden = true;
        byId("jobs-empty").hidden = false;
      }
      ui.toast(failureMessage, "error");
      return;
    }
    const updatedAt = new Date().toISOString();
    try {
      saveSessionValue("vc_jobs_last", JSON.stringify({ response: result.data, updatedAt }));
    } catch (_) {}
    renderJobs(normalizeJobsResponse(result.data), updatedAt);
    ui.toast(result.data && result.data.sample_data ? "Sample listings loaded. They are not live vacancies." : "Job recommendations refreshed.");
  }

  function renderRoleOptions(options, selected) {
    const root = byId("role-chips");
    root.replaceChildren();
    const selectedSet = new Set(selected || []);
    (options || []).forEach((name) => {
      const label = document.createElement("label");
      label.className = "vc-role-chip";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = String(name);
      input.checked = selectedSet.has(String(name));
      const caption = document.createElement("span");
      caption.className = "vc-role-caption";
      caption.textContent = String(name);
      const check = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      check.setAttribute("viewBox", "0 0 20 20");
      check.setAttribute("aria-hidden", "true");
      check.setAttribute("focusable", "false");
      check.classList.add("vc-role-check");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "m4 10 4 4 8-9");
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "2");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      check.append(path);
      caption.append(check);
      label.append(input, caption);
      root.append(label);
    });
    updateRoleCount();
  }

  function updateRoleCount() {
    const count = document.querySelectorAll("#role-chips input:checked").length;
    byId("roles-count").textContent = count + " / 3 roles";
    document.querySelectorAll("#role-chips .vc-role-chip").forEach((label) => {
      const input = label.querySelector("input");
      const atLimit = count >= 3 && !input.checked;
      input.disabled = atLimit;
      label.classList.toggle("is-disabled", atLimit);
      if (atLimit) label.title = "Maximum 3 roles";
      else label.removeAttribute("title");
    });
  }

  function fillPreferences(preferences) {
    const value = preferences || {};
    byId("job-keywords").value = value.keywords || "";
    byId("job-location").value = value.location || "";
    byId("job-level").value = value.level || "fresher";
    renderRoleOptions(window.vcJobRoleOptions || [], value.roles || []);
  }

  async function loadPreferences() {
    const result = await ui.api("/phase2/jobs/preferences");
    if (!result.ok) {
      setNotice("Could not load saved job preferences. You can still refresh your skill-based matches.", "warning", false);
      return null;
    }
    window.vcJobRoleOptions = result.data.role_options || [];
    if (!sessionValue("vc_jobs_source_mode", "")) {
      sourceMode = result.data.default_source_mode === "credible" ? "credible" : "all";
      saveSessionValue("vc_jobs_source_mode", sourceMode);
    }
    renderSourceMode();
    fillPreferences(result.data.preferences);
    return result.data;
  }

  async function savePreferences(useSkills) {
    const saveButton = byId("save-job-search");
    const skillsButton = byId("use-my-skills");
    saveButton.disabled = true;
    skillsButton.disabled = true;
    const roles = useSkills
      ? []
      : Array.from(document.querySelectorAll("#role-chips input:checked")).map((input) => input.value).slice(0, 3);
    const body = useSkills
      ? { roles: [], keywords: "", location: "", level: "fresher" }
      : {
          roles,
          keywords: byId("job-keywords").value,
          location: byId("job-location").value,
          level: byId("job-level").value
        };
    let result;
    try {
      result = await ui.api("/phase2/jobs/preferences", {
        method: "PUT",
        body: JSON.stringify(body),
        timeout: 60000
      });
    } catch (_) {
      result = { ok: false, message: "Could not save these job preferences. Try again." };
    } finally {
      saveButton.disabled = false;
      skillsButton.disabled = false;
    }
    if (!result.ok) {
      setNotice(result.message || "Could not save these job preferences.", "error", false);
      return;
    }
    fillPreferences(result.data.preferences);
    removeSessionValue("vc_jobs_last_request_at");
    await refreshJobs(true);
  }

  async function start() {
    byId("saved-icon").append(ui.icon("bookmark"));
    byId("empty-jobs-icon").append(ui.icon("compass"));
    byId("jsearch-icon").append(ui.icon("external"));
    renderSourceMode();
    refreshButtons.forEach((button) => button.addEventListener("click", () => refreshJobs(false)));
    byId("job-source-mode").addEventListener("click", (event) => {
      const button = event.target.closest("[data-source-mode]");
      if (!button || button.disabled || button.dataset.sourceMode === sourceMode) return;
      sourceMode = button.dataset.sourceMode === "credible" ? "credible" : "all";
      saveSessionValue("vc_jobs_source_mode", sourceMode);
      renderSourceMode();
      refreshJobs(true, true);
    });
    byId("role-chips").addEventListener("change", (event) => {
      if (document.querySelectorAll("#role-chips input:checked").length > 3) {
        event.target.checked = false;
        ui.toast("Choose up to three roles.");
      }
      updateRoleCount();
    });
    byId("save-job-search").addEventListener("click", () => savePreferences(false));
    byId("use-my-skills").addEventListener("click", () => savePreferences(true));
    byId("open-saved").addEventListener("click", openSaved);
    byId("close-saved").addEventListener("click", closeSaved);
    byId("saved-backdrop").addEventListener("click", closeSaved);
    byId("show-more-jobs").addEventListener("click", () => {
      visibleLimit = Math.min(30, visibleLimit + 10);
      if (currentResponse) renderJobs(currentResponse, lastUpdatedAt, true);
    });
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeSaved(); });
    setSavedCount();
    if (demoMode) {
      byId("job-preferences").hidden = true;
      document.querySelectorAll("[data-source-mode]").forEach((button) => { button.disabled = true; });
      ui.injectNav("jobs", demo.user);
      const fixture = { jobs: demo.jobs, sample_data: true, source: "snapshot", snapshot_reason: "demo_mode", attribution: "Jobs via JSearch", banner: "Sample listings, not live.", cache_hits: 0 };
      renderJobs(normalizeJobsResponse(fixture), new Date().toISOString());
      const badge = document.createElement("p");
      badge.className = "vc-demo-badge";
      badge.textContent = "DEMO PREVIEW · Sample jobs, not live results";
      document.querySelector(".vc-shell").prepend(badge);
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
    ui.injectNav("jobs", identity.data);
    const preferences = await loadPreferences();
    if (preferences && preferences.demo_mode) {
      await refreshJobs(true);
      return;
    }
    if (!restoreLastResults()) {
      byId("jobs-empty").hidden = false;
      byId("jobs-results").hidden = true;
    }
  }

  start();
})();
