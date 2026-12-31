(function () {
  "use strict";

  const STORAGE = {
    scheme: "color-scheme",
    fontScale: "ca-brief-font-scale",
    checks: "ca-brief-checks-v1",
    bookmarks: "ca-brief-bookmarks-v1",
  };

  const PILLAR_META = {
    macro: {
      label: "Macro",
      color: "var(--p-macro)",
      bg: "var(--p-macro-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.6"/><path d="M3 10h14M10 3a11 11 0 0 1 0 14M10 3a11 11 0 0 0 0 14" stroke="currentColor" stroke-width="1.4"/></svg>',
    },
    markets: {
      label: "Markets & Deals",
      color: "var(--p-markets)",
      bg: "var(--p-markets-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M3 14.5 7.5 10l3.2 3L17 6.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/><path d="M13 6.5h4v4" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    },
    directtax: {
      label: "Direct Tax",
      color: "var(--p-dtax)",
      bg: "var(--p-dtax-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M10 2.5 3.5 5.5v4.8c0 4 2.8 6.4 6.5 7.4 3.7-1 6.5-3.4 6.5-7.4V5.5L10 2.5Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="m7.3 10.2 1.8 1.8 3.6-3.8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    },
    indirecttax: {
      label: "GST & Customs",
      color: "var(--p-itax)",
      bg: "var(--p-itax-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M4 5.5h12l-1.5 9H5.5L4 5.5Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M7.5 5.5V4a2.5 2.5 0 0 1 5 0v1.5" stroke="currentColor" stroke-width="1.6"/></svg>',
    },
    corplaw: {
      label: "Corp Law & SEBI",
      color: "var(--p-corp)",
      bg: "var(--p-corp-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M3 7h14M10 3v14M4.5 7l-2 5h4l-2-5ZM15.5 7l-2 5h4l-2-5ZM6 17h8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    },
    standards: {
      label: "Audit & ESG",
      color: "var(--p-std)",
      bg: "var(--p-std-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M4.5 3.5h8l3 3v10a1 1 0 0 1-1 1h-10a1 1 0 0 1-1-1v-12a1 1 0 0 1 1-1Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M7 9h6M7 12h6M7 15h3.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    },
    realestate: {
      label: "Real Estate",
      color: "var(--p-re)",
      bg: "var(--p-re-bg)",
      icon: '<svg viewBox="0 0 20 20" fill="none"><path d="M3.5 17V6.5L9.5 3v14M9.5 9h7v8M2 17h16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M6.5 8v1M6.5 11.5v1M13 12v1" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
    },
  };

  const el = {
    siteHeader: document.getElementById("site-header"),
    pillarNavWrap: document.getElementById("pillar-nav-wrap"),
    progress: document.getElementById("reading-progress"),
    sampleBadge: document.getElementById("sample-badge"),
    brandTag: document.getElementById("brand-edition-tag"),
    modeFull: document.getElementById("mode-full"),
    modeActions: document.getElementById("mode-actions"),
    modeActionCount: document.getElementById("mode-action-count"),
    archiveBtn: document.getElementById("archive-btn"),
    archiveBtnLabel: document.getElementById("archive-btn-label"),
    searchToggle: document.getElementById("search-toggle"),
    searchBar: document.getElementById("search-bar"),
    searchInput: document.getElementById("search-input"),
    searchCount: document.getElementById("search-count"),
    searchClear: document.getElementById("search-clear"),
    fontBtn: document.getElementById("font-btn"),
    copyBtn: document.getElementById("copy-btn"),
    themeToggle: document.getElementById("theme-toggle"),
    printBtn: document.getElementById("print-btn"),
    pillarNav: document.getElementById("pillar-nav"),
    marketSection: document.getElementById("market-pulse-section"),
    marketGrid: document.getElementById("market-pulse-grid"),
    metaDate: document.getElementById("meta-date"),
    metaReadtime: document.getElementById("meta-readtime"),
    metaWords: document.getElementById("meta-words"),
    metaUpdated: document.getElementById("meta-updated"),
    heroTitle: document.getElementById("hero-title"),
    heroSubtitle: document.getElementById("hero-subtitle"),
    ringFg: document.getElementById("ring-fg"),
    ringPct: document.getElementById("ring-pct"),
    trackerSummary: document.getElementById("tracker-summary"),
    trackerBreakdown: document.getElementById("tracker-breakdown"),
    heroActionsBtn: document.getElementById("hero-actions-btn"),
    heroCopyBtn: document.getElementById("hero-copy-btn"),
    actionablesView: document.getElementById("actionables-view"),
    article: document.getElementById("issue-article"),
    sourcesDrawer: document.getElementById("sources-drawer"),
    sourcesCount: document.getElementById("sources-count"),
    sourcesList: document.getElementById("sources-list"),
    footerModel: document.getElementById("footer-model"),
    drawer: document.getElementById("archive-drawer"),
    drawerClose: document.getElementById("drawer-close"),
    tabArchive: document.getElementById("tab-archive"),
    tabSaved: document.getElementById("tab-saved"),
    savedCountPill: document.getElementById("saved-count-pill"),
    panelArchive: document.getElementById("drawer-panel-archive"),
    panelSaved: document.getElementById("drawer-panel-saved"),
    backToTop: document.getElementById("back-to-top"),
    toast: document.getElementById("toast"),
  };

  let issues = Array.isArray(window.CA_BRIEF_ISSUES) ? [...window.CA_BRIEF_ISSUES] : [];
  let activeIssue = null;
  let currentMode = "full";
  let activePillarFilter = "all";
  let currentActions = []; // [{id, group, pillarKey, title, text, targetId}]
  let currentGlanceSummary = []; // [{pillar, dev, metric}]
  let scrollSpyObserver = null;
  let toastTimer = null;

  /* ---------------- LocalStorage helpers ---------------- */
  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }
  function writeJson(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch {}
  }

  let checkState = readJson(STORAGE.checks, {});
  let bookmarks = readJson(STORAGE.bookmarks, []);

  function getIssueChecks(dateKey) {
    return checkState[dateKey] || {};
  }

  function isChecked(dateKey, actionId) {
    return Boolean(getIssueChecks(dateKey)[actionId]);
  }

  function toggleCheck(dateKey, actionId) {
    if (!checkState[dateKey]) checkState[dateKey] = {};
    if (checkState[dateKey][actionId]) delete checkState[dateKey][actionId];
    else checkState[dateKey][actionId] = true;
    writeJson(STORAGE.checks, checkState);
    syncCheckUI();
  }

  function resetIssueChecks(dateKey) {
    delete checkState[dateKey];
    writeJson(STORAGE.checks, checkState);
    syncCheckUI();
    showToast("Checklist reset for today");
  }

  function isBookmarked(key) {
    return bookmarks.some((b) => b.key === key);
  }

  function toggleBookmark(meta) {
    const idx = bookmarks.findIndex((b) => b.key === meta.key);
    if (idx >= 0) {
      bookmarks.splice(idx, 1);
      showToast("Removed from saved");
    } else {
      bookmarks.unshift(meta);
      showToast("Saved to Library");
    }
    writeJson(STORAGE.bookmarks, bookmarks);
    syncBookmarkUI();
  }

  /* ---------------- Toast ---------------- */
  function showToast(msg) {
    if (!el.toast) return;
    el.toast.textContent = msg;
    el.toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.toast.hidden = true;
    }, 2200);
  }

  /* ---------------- Theme & Font Scale ---------------- */
  const colorMeta = document.querySelector('meta[name="color-scheme"]');
  const systemDarkMQ = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredScheme() {
    try {
      const v = localStorage.getItem(STORAGE.scheme);
      return v === "light" || v === "dark" ? v : null;
    } catch {
      return null;
    }
  }
  function applyScheme(v) {
    if (colorMeta) colorMeta.content = v === "light" || v === "dark" ? v : "light dark";
  }

  el.themeToggle.addEventListener("click", () => {
    const current = getStoredScheme() || (systemDarkMQ.matches ? "dark" : "light");
    const target = current === "dark" ? "light" : "dark";
    const sys = systemDarkMQ.matches ? "dark" : "light";
    try {
      if (target === sys) {
        localStorage.removeItem(STORAGE.scheme);
        applyScheme(null);
      } else {
        localStorage.setItem(STORAGE.scheme, target);
        applyScheme(target);
      }
    } catch {
      applyScheme(target);
    }
  });

  window.addEventListener("storage", (e) => {
    if (e.key === STORAGE.scheme) applyScheme(e.newValue);
  });

  el.fontBtn?.addEventListener("click", () => {
    const cur = document.documentElement.dataset.fontScale || "md";
    const next = cur === "md" ? "lg" : cur === "lg" ? "sm" : "md";
    if (next === "md") {
      delete document.documentElement.dataset.fontScale;
      try {
        localStorage.removeItem(STORAGE.fontScale);
      } catch {}
    } else {
      document.documentElement.dataset.fontScale = next;
      try {
        localStorage.setItem(STORAGE.fontScale, next);
      } catch {}
    }
    showToast(`Text size: ${next === "lg" ? "Large" : next === "sm" ? "Compact" : "Default"}`);
  });

  /* ---------------- Progress bar fallback & sticky offsets ---------------- */
  if (!window.CSS || !CSS.supports("animation-timeline", "scroll()")) {
    const updateProgress = () => {
      const scrollable = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      el.progress.style.transform = `scaleX(${Math.min(1, Math.max(0, window.scrollY / scrollable))})`;
    };
    window.addEventListener("scroll", updateProgress, { passive: true });
    window.addEventListener("resize", updateProgress, { passive: true });
    updateProgress();
  }

  const mobileMQ = window.matchMedia("(max-width: 720px)");
  function syncStickyOffsets() {
    const headerH = mobileMQ.matches ? 0 : el.siteHeader?.offsetHeight || 0;
    const navH = el.pillarNavWrap?.offsetHeight || 0;
    document.documentElement.style.setProperty("--header-h", `${headerH}px`);
    document.documentElement.style.setProperty("--header-offset", `${headerH + navH + 14}px`);
  }
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(syncStickyOffsets);
    if (el.siteHeader) ro.observe(el.siteHeader);
    if (el.pillarNavWrap) ro.observe(el.pillarNavWrap);
  }
  window.addEventListener("resize", syncStickyOffsets, { passive: true });

  el.backToTop?.addEventListener("click", () => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
  });
  window.addEventListener(
    "scroll",
    () => {
      if (el.backToTop) el.backToTop.hidden = window.scrollY < 450;
    },
    { passive: true }
  );

  /* ---------------- Safe HTML / Markdown helpers ---------------- */
  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function sanitizeUrl(rawUrl) {
    const trimmed = String(rawUrl || "").trim();
    return /^(https?:\/\/|mailto:)/i.test(trimmed) ? trimmed : "#";
  }

  function stripBold(text) {
    return String(text || "").replace(/\*\*/g, "").replace(/\*/g, "").trim();
  }

  function renderInline(raw) {
    const placeholders = [];
    let text = String(raw || "").replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
      const safe = sanitizeUrl(url);
      const token = `\u0000L${placeholders.length}\u0000`;
      const attrs = safe === "#" ? "" : ' target="_blank" rel="noopener noreferrer"';
      placeholders.push(`<a href="${escapeHtml(safe)}"${attrs}>${escapeHtml(label)}</a>`);
      return token;
    });
    text = escapeHtml(text);
    text = text.replace(/`([^`]+)`/g, "<code>$1</code>");
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");
    return text.replace(/\u0000L(\d+)\u0000/g, (_, idx) => placeholders[Number(idx)] || "");
  }

  function slugify(value) {
    return String(value).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  }

  function detectPillarKey(text) {
    const s = String(text || "").toLowerCase();
    if (/\b(indirect|gst|gstat|cbic|customs|dgft|ftp)\b/.test(s)) return "indirecttax";
    if (/\b(direct tax|cbdt|itat|litigation|income tax|tds|itr|transfer pricing)\b/.test(s)) return "directtax";
    if (/\b(corporate law|sebi|ibc|ibbi|nclt|fema|mca|companies act|icai)\b/.test(s)) return "corplaw";
    if (/\b(real estate|property|reit|reits|rera|office|gcc|infrastructure)\b/.test(s)) return "realestate";
    if (/\b(accounting|audit|ind as|ifrs|gaap|nfra|esg|brsr|standards)\b/.test(s)) return "standards";
    if (/\b(market|markets|equity|nifty|sensex|fii|dii|micro|deal|deals|ipo|m&a)\b/.test(s)) return "markets";
    if (/\b(macro|macroeconomics|rbi|fed|inflation|g-sec|cpi|gdp)\b/.test(s)) return "macro";
    if (/\b(tax|regulatory)\b/.test(s)) return "directtax";
    return "macro";
  }

  function shortNavLabel(heading) {
    if (/^at a glance/i.test(heading)) return "Overview";
    if (/^deep-dive spotlight/i.test(heading)) return "Spotlight";
    if (/^1\.\s*macro/i.test(heading)) return "Macro";
    if (/^2\.\s*(micro|markets)/i.test(heading)) return "Markets";
    if (/^3\.\s*direct tax/i.test(heading)) return "Direct Tax";
    if (/^3\.\s*ca regulatory/i.test(heading)) return "Tax & Reg";
    if (/^4\.\s*indirect tax/i.test(heading)) return "GST & Customs";
    if (/^4\.\s*accounting/i.test(heading)) return "Standards";
    if (/^5\.\s*corporate law/i.test(heading)) return "Corp Law";
    if (/^5\.\s*real estate/i.test(heading)) return "Real Estate";
    if (/^6\.\s*accounting/i.test(heading)) return "Audit & ESG";
    if (/^7\.\s*real estate/i.test(heading)) return "Real Estate";
    if (/^quick hits/i.test(heading)) return "Radar";
    if (/^7-day compliance/i.test(heading)) return "Calendar";
    return heading.length > 18 ? heading.slice(0, 16).trim() + "…" : heading;
  }

  function formatShortDate(issue) {
    const key = String(issue?.date_key || "");
    const m = key.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (m) {
      const dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
      return dt.toLocaleDateString("en-GB", { weekday: "short", day: "2-digit", month: "short" });
    }
    return issue?.date_label || key || "Issue";
  }

  function isHr(line) {
    return /^(-{3,}|\*{3,}|_{3,})$/.test(line.trim());
  }

  function isTableSeparator(line) {
    return /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(line.trim());
  }

  function splitTableRow(line) {
    let t = line.trim();
    if (t.startsWith("|")) t = t.slice(1);
    if (t.endsWith("|")) t = t.slice(0, -1);
    return t.split("|").map((c) => c.trim());
  }

  function cleanBrackets(text) {
    return String(text || "").replace(/^\[+|\]+$/g, "").replace(/\s+/g, " ").trim();
  }

  function parseItemHeading(text) {
    const clean = text.trim().replace(/:$/, "").trim();
    const match = clean.match(/^\*\*(.+?)\*\*(?:\s*\(([^)]+)\))?:?$/);
    if (match) {
      let title = match[1].trim().replace(/:$/, "").trim();
      let ref = (match[2] || "").trim();
      if (!ref) {
        const inner = title.match(/^(.*?)\s*\(([^()]{3,})\)\s*$/);
        if (inner) {
          title = inner[1].trim();
          ref = inner[2].trim();
        }
      }
      return { title: cleanBrackets(title), ref: cleanBrackets(ref) };
    }
    const fallback = clean.replace(/\*\*/g, "").trim();
    const inner = fallback.match(/^(.*?)\s*\(([^()]{3,})\)\s*:?$/);
    if (inner) return { title: cleanBrackets(inner[1]), ref: cleanBrackets(inner[2]) };
    return { title: cleanBrackets(fallback), ref: "" };
  }

  /* ---------------- Live Market Pulse Sparklines ---------------- */
  function buildSparklineSvg(series, strokeColor, gradId) {
    if (!Array.isArray(series) || series.length < 2) return "";
    const w = 132;
    const h = 26;
    const pad = 3;
    const min = Math.min(...series);
    const max = Math.max(...series);
    const span = max - min || 1;
    const pts = series.map((val, idx) => {
      const x = (idx / (series.length - 1)) * (w - pad * 2) + pad;
      const y = h - pad - ((val - min) / span) * (h - pad * 2);
      return [x, y];
    });
    const linePath = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L${pts[pts.length - 1][0].toFixed(1)},${h} L${pts[0][0].toFixed(1)},${h} Z`;
    const [lx, ly] = pts[pts.length - 1];
    return `
      <svg class="market-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${strokeColor}" stop-opacity="0.26" />
            <stop offset="100%" stop-color="${strokeColor}" stop-opacity="0.01" />
          </linearGradient>
        </defs>
        <path d="${areaPath}" fill="url(#${gradId})" />
        <path d="${linePath}" fill="none" stroke="${strokeColor}" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" />
        <circle cx="${lx.toFixed(1)}" cy="${ly.toFixed(1)}" r="2.3" fill="${strokeColor}" />
      </svg>
    `;
  }

  function renderMarketPulse(issue) {
    const pulse = Array.isArray(issue?.market_pulse) ? issue.market_pulse : [];
    if (!pulse.length) {
      el.marketSection.hidden = true;
      return;
    }
    el.marketGrid.innerHTML = pulse
      .map((m, idx) => {
        const pct = Number(m.change_pct || 0);
        const isEquity = m.id === "nifty" || m.id === "sensex" || m.id === "sp500";
        let deltaCls = "is-neutral";
        let stroke = "#64748b";
        if (Math.abs(pct) >= 0.01) {
          if (isEquity) {
            deltaCls = pct > 0 ? "is-up" : "is-down";
            stroke = pct > 0 ? "#10b981" : "#f43f5e";
          } else {
            deltaCls = pct > 0 ? "is-macro-up" : "is-up";
            stroke = pct > 0 ? "#d97706" : "#10b981";
          }
        }
        const sign = pct > 0 ? "+" : "";
        const priceStr = `${m.prefix || ""}${Number(m.price).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${m.suffix || ""}`;
        const min7 = Math.min(...(m.series || [m.price]));
        const max7 = Math.max(...(m.series || [m.price]));
        return `
          <div class="market-tile" title="7-day range: ${escapeHtml(m.prefix || "")}${min7.toLocaleString("en-IN")} – ${max7.toLocaleString("en-IN")}${escapeHtml(m.suffix || "")}">
            <div class="market-tile-top">
              <span class="market-label">${escapeHtml(m.label)}</span>
              <span class="market-delta ${deltaCls}">${sign}${pct.toFixed(2)}%</span>
            </div>
            <div class="market-price">${escapeHtml(priceStr)}</div>
            ${buildSparklineSvg(m.series, stroke, `sp-grad-${idx}`)}
          </div>
        `;
      })
      .join("");
    el.marketSection.hidden = false;
  }

  function keepAcronymsTogether(text) {
    return String(text || "")
      .replace(/\bInd AS (\d+)/g, "Ind\u00a0AS\u00a0$1")
      .replace(/\bFY (\d{4}-\d{2})/g, "FY\u00a0$1")
      .replace(/\bSection (\d+[A-Z()]*)/g, "Section\u00a0$1");
  }

  /* ---------------- Spotlight Key Stat Extractor ---------------- */
  function extractSpotlightStats(bodyText) {
    const stats = [];
    const effMatch = bodyText.match(/effective\s+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Z][a-z]+\s+\d{4})/i);
    if (effMatch) stats.push({ k: "Effective date", v: effMatch[1].trim() });

    const notifiedMatch = bodyText.match(/On\s+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Z][a-z]+\s+\d{4}),\s+the\s+([A-Za-z ()]+?)(?:\s+officially)?\s+notified/i);
    if (notifiedMatch) stats.push({ k: "Notified", v: notifiedMatch[1].trim() });

    const stdMatch = bodyText.match(/\b(Ind AS \d+|IFRS \d+|ASU \d{4}-\d+|Section \d+[A-Z()]*)/);
    if (stdMatch) stats.push({ k: "Core standard", v: stdMatch[1] });

    const pctMatch = bodyText.match(/(\d{1,2}\.\d%)/);
    if (pctMatch && stats.length < 3) stats.push({ k: "Key figure", v: pctMatch[1] });

    const fyMatch = bodyText.match(/\b(FY\s?\d{4}-\d{2})/);
    if (fyMatch && stats.length < 3) stats.push({ k: "Reporting cycle", v: fyMatch[1] });

    return stats.slice(0, 3);
  }

  /* ---------------- Calendar Urgency + .ics Export ---------------- */
  function parseDeadlineDate(text) {
    const m = String(text || "").match(/(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})/i);
    if (!m) return null;
    const months = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
    const mo = months[m[2].slice(0, 3).toLowerCase()];
    return new Date(Number(m[3]), mo, Number(m[1]));
  }

  function urgencyBadge(dt) {
    if (!dt) return { label: "UPCOMING", cls: "urgency-normal" };
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const diff = Math.round((dt.getTime() - today.getTime()) / 86400000);
    if (diff < 0) return { label: "PAST", cls: "urgency-normal" };
    if (diff === 0) return { label: "TODAY", cls: "urgency-now" };
    if (diff === 1) return { label: "TOMORROW", cls: "urgency-now" };
    if (diff <= 7) return { label: `IN ${diff} DAYS`, cls: "urgency-soon" };
    return { label: `IN ${diff} DAYS`, cls: "urgency-normal" };
  }

  function downloadIcs(title, org, desc, dt) {
    if (!dt) return;
    const pad = (n) => String(n).padStart(2, "0");
    const stamp = `${dt.getFullYear()}${pad(dt.getMonth() + 1)}${pad(dt.getDate())}`;
    const nextDt = new Date(dt.getTime() + 86400000);
    const endStamp = `${nextDt.getFullYear()}${pad(nextDt.getMonth() + 1)}${pad(nextDt.getDate())}`;
    const clean = (s) => String(s || "").replace(/[\r\n]+/g, " ").replace(/([,;\\])/g, "\\$1");
    const ics = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//CA Daily Brief//Compliance Calendar//EN",
      "BEGIN:VEVENT",
      `UID:ca-brief-${stamp}-${slugify(title)}@cadailybrief`,
      `DTSTART;VALUE=DATE:${stamp}`,
      `DTEND;VALUE=DATE:${endStamp}`,
      `SUMMARY:${clean(`[CA Deadline] ${title}`)}`,
      `DESCRIPTION:${clean(`${org} — ${desc}`)}`,
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");

    const blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ca-deadline-${stamp}.ics`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast("Calendar reminder downloaded (.ics)");
  }

  /* ---------------- Markdown Block Renderer ---------------- */
  function renderSimpleBlocks(lines) {
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i].trim();
      if (!line || isHr(line)) {
        i += 1;
        continue;
      }
      if (/^>\s?/.test(line)) {
        const q = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          q.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        out.push(`<blockquote class="brief-callout">${renderInline(q.join(" "))}</blockquote>`);
        continue;
      }
      if (/^\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          items.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ol>${items.join("")}</ol>`);
        continue;
      }
      if (/^[-*]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ul>${items.join("")}</ul>`);
        continue;
      }
      const p = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !isHr(lines[i].trim()) &&
        !/^[-*]\s+/.test(lines[i].trim()) &&
        !/^\d+\.\s+/.test(lines[i].trim()) &&
        !/^>\s?/.test(lines[i].trim()) &&
        !/^###\s+/.test(lines[i].trim())
      ) {
        p.push(lines[i].trim());
        i += 1;
      }
      if (p.length) out.push(`<p>${renderInline(p.join(" "))}</p>`);
    }
    return out.join("");
  }

  function extractTable(lines) {
    let i = 0;
    while (i < lines.length) {
      const line = lines[i].trim();
      if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        const headers = splitTableRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().includes("|")) {
          rows.push(splitTableRow(lines[i]));
          i += 1;
        }
        return { headers, rows };
      }
      i += 1;
    }
    return null;
  }

  function renderGlanceBento(sectionTitle, bodyLines, sectionId, pillarIdMap) {
    const tbl = extractTable(bodyLines);
    if (!tbl) {
      return `<section id="${sectionId}" class="brief-section" tabindex="-1"><div class="section-header-bar"><h2 class="section-heading">${escapeHtml(sectionTitle)}</h2></div><div class="brief-prose">${renderSimpleBlocks(bodyLines)}</div></section>`;
    }

    currentGlanceSummary = tbl.rows.map((cells) => ({
      pillar: stripBold(cells[0] || ""),
      dev: stripBold(cells[1] || ""),
      metric: stripBold(cells[2] || ""),
    }));

    const cards = tbl.rows
      .map((cells) => {
        const [pillar = "", dev = "", metric = "", impact = ""] = cells;
        const pKey = detectPillarKey(pillar);
        const pm = PILLAR_META[pKey];
        const targetId = pillarIdMap[pKey] || "";
        return `
          <a class="bento-card" href="${targetId ? `#${targetId}` : "#brief-content"}" style="--pillar-color:${pm.color};--pillar-bg:${pm.bg}">
            <div class="bento-top">
              <span class="bento-pillar"><span class="bento-dot"></span>${escapeHtml(stripBold(pillar))}</span>
              <span class="bento-jump">Jump ↓</span>
            </div>
            <h3 class="bento-title">${renderInline(dev)}</h3>
            ${metric ? `<div class="bento-metric">${renderInline(metric)}</div>` : ""}
            ${impact ? `<div class="bento-impact">${renderInline(impact)}</div>` : ""}
          </a>
        `;
      })
      .join("");

    const gridCls = tbl.rows.length >= 6 ? "bento-grid bento-grid-7" : "bento-grid bento-grid-5";
    return `
      <section id="${sectionId}" class="brief-section" tabindex="-1">
        <div class="section-header-bar">
          <h2 class="section-heading">At a Glance</h2>
          <span class="section-meta-pill">${tbl.rows.length} key themes</span>
        </div>
        <div class="${gridCls}">${cards}</div>
      </section>
    `;
  }

  function renderSpotlight(sectionTitle, bodyLines, sectionId, dateKey) {
    const subs = [];
    let current = { heading: "", lines: [] };
    for (const raw of bodyLines) {
      if (isHr(raw.trim())) continue;
      const m = raw.trim().match(/^###\s+(.+)$/);
      if (m) {
        if (current.heading || current.lines.some((l) => l.trim())) subs.push(current);
        current = { heading: m[1].trim(), lines: [] };
      } else {
        current.lines.push(raw);
      }
    }
    if (current.heading || current.lines.some((l) => l.trim())) subs.push(current);

    const displayTitle = sectionTitle.replace(/^Deep-Dive Spotlight:\s*/i, "").trim();
    const rawText = bodyLines.join("\n");
    const stats = extractSpotlightStats(rawText);
    const statsHtml = stats.length
      ? `<div class="spot-stats">${stats.map((s) => `<div class="spot-stat-chip"><span class="spot-stat-k">${escapeHtml(s.k)}</span><span class="spot-stat-v">${escapeHtml(s.v)}</span></div>`).join("")}</div>`
      : "";

    const blocks = subs
      .filter((s) => s.heading)
      .map((s) => {
        const isPlaybook = /playbook/i.test(s.heading);
        const isLead = /what happened|key numbers/i.test(s.heading);
        if (isPlaybook) {
          const items = [];
          s.lines.forEach((line) => {
            const m = line.trim().match(/^[-*]\s+(.+)$/);
            if (m) items.push(m[1].trim());
          });
          if (items.length) {
            const listHtml = items
              .map((rawItem, idx) => {
                const actionId = `playbook-${idx}`;
                const colonMatch = rawItem.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
                const cleanTitle = colonMatch ? stripBold(colonMatch[1]).replace(/:$/, "").trim() : stripBold(rawItem.split(":")[0] || `Step ${idx + 1}`);
                const cleanDesc = colonMatch ? stripBold(colonMatch[2]).trim() : stripBold(rawItem);
                currentActions.push({
                  id: actionId,
                  group: "Spotlight Playbook",
                  pillarKey: "corplaw",
                  title: cleanTitle,
                  text: cleanDesc || cleanTitle,
                  targetId: sectionId,
                });
                const checked = isChecked(dateKey, actionId);
                return `
                  <li class="playbook-item ${checked ? "is-done" : ""}" data-action-id="${actionId}">
                    <input type="checkbox" ${checked ? "checked" : ""} data-check-id="${actionId}" aria-label="${escapeHtml(cleanTitle)}" />
                    <span class="playbook-text">${renderInline(rawItem)}</span>
                  </li>
                `;
              })
              .join("");
            return `
              <div class="spotlight-sub spotlight-sub-playbook">
                <h3>${escapeHtml(s.heading)}</h3>
                <ul class="playbook-list">${listHtml}</ul>
              </div>
            `;
          }
        }
        return `
          <div class="spotlight-sub ${isLead ? "spotlight-sub-lead" : ""}">
            <h3>${escapeHtml(s.heading)}</h3>
            ${renderSimpleBlocks(s.lines)}
          </div>
        `;
      })
      .join("");

    return `
      <section id="${sectionId}" class="brief-section section-spotlight" tabindex="-1">
        <span class="spotlight-eyebrow">Deep-Dive Spotlight</span>
        <h2 class="section-heading">${escapeHtml(keepAcronymsTogether(displayTitle || sectionTitle))}</h2>
        ${statsHtml}
        <div class="spotlight-grid">${blocks}</div>
      </section>
    `;
  }

  function renderPillar(sectionTitle, bodyLines, sectionId, dateKey) {
    const pKey = detectPillarKey(sectionTitle);
    const pm = PILLAR_META[pKey];
    const items = [];
    let currentItem = null;
    const hasH3Items = bodyLines.some((l) => /^###\s+/.test(l.trim()));

    for (const raw of bodyLines) {
      if (isHr(raw.trim())) continue;

      if (hasH3Items) {
        const h3 = raw.trim().match(/^###\s+(.+)$/);
        const bullet = raw.match(/^\s*[-*]\s+(.+)$/);
        if (h3) {
          if (currentItem) items.push(currentItem);
          currentItem = { header: h3[1].trim(), bullets: [], extra: [], headerComplete: true };
        } else if (bullet && currentItem) {
          currentItem.bullets.push(bullet[1].trim());
        } else if (currentItem && raw.trim()) {
          if (currentItem.bullets.length) {
            currentItem.bullets[currentItem.bullets.length - 1] += " " + raw.trim();
          } else {
            currentItem.extra.push(raw.trim());
          }
        }
        continue;
      }

      const topBullet = raw.match(/^[-*]\s+(.+)$/);
      const nestedBullet = raw.match(/^\s{2,}[-*]\s+(.+)$/);
      if (nestedBullet && currentItem) {
        currentItem.bullets.push(nestedBullet[1].trim());
      } else if (topBullet) {
        if (currentItem) items.push(currentItem);
        currentItem = {
          header: topBullet[1].trim(),
          bullets: [],
          extra: [],
          headerComplete: /\*\*:?\s*$/.test(topBullet[1].trim()),
        };
      } else if (currentItem && raw.trim()) {
        if (!currentItem.bullets.length && !currentItem.headerComplete) {
          const piece = raw.trim();
          const glue = /\d$/.test(currentItem.header) && /^\d/.test(piece) ? "" : " ";
          currentItem.header += glue + piece;
          if (/\*\*:?\s*$/.test(piece)) currentItem.headerComplete = true;
        } else {
          currentItem.extra.push(raw.trim());
        }
      }
    }
    if (currentItem) items.push(currentItem);

    const wordsInSec = bodyLines.join(" ").split(/\s+/).filter(Boolean).length;
    const minRead = Math.max(1, Math.round(wordsInSec / 220));
    const displayName = sectionTitle.replace(/^\d+\.\s*/, "");

    const cards = items
      .map((item, idx) => {
        const { title, ref } = parseItemHeading(item.header);
        const entryId = `${sectionId}-item-${idx}`;
        const bmKey = `${dateKey}::${entryId}`;
        const saved = isBookmarked(bmKey);

        const facetsHtml = item.bullets
          .map((b) => {
            const m = b.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
            if (m) {
              const label = m[1].replace(/:$/, "").trim();
              const content = m[2].trim();
              const isAction = /actionable|playbook|check/i.test(label);
              if (isAction) {
                const actionId = `act-${pKey}-${idx}`;
                currentActions.push({
                  id: actionId,
                  group: pm.label,
                  pillarKey: pKey,
                  title,
                  text: stripBold(content),
                  targetId: entryId,
                });
                const checked = isChecked(dateKey, actionId);
                return `
                  <label class="action-check ${checked ? "is-done" : ""}" data-action-id="${actionId}">
                    <input type="checkbox" ${checked ? "checked" : ""} data-check-id="${actionId}" />
                    <span class="action-check-body">
                      <span class="action-check-label">${escapeHtml(label)}</span>
                      <span class="action-check-text">${renderInline(content)}</span>
                    </span>
                  </label>
                `;
              }
              return `<div class="facet"><span class="facet-label">${escapeHtml(label)}:</span> ${renderInline(content)}</div>`;
            }
            return `<div class="facet">${renderInline(b)}</div>`;
          })
          .join("");

        return `
          <article class="entry" id="${entryId}" data-pillar="${pKey}" data-bm-key="${escapeHtml(bmKey)}" style="--pillar-color:${pm.color};--pillar-bg:${pm.bg}">
            <div class="entry-rail">
              <div class="entry-ref">${ref ? escapeHtml(ref) : escapeHtml(pm.label)}</div>
              <div class="entry-tools">
                <button
                  type="button"
                  class="bookmark-btn ${saved ? "is-saved" : ""}"
                  data-bm-btn="${escapeHtml(bmKey)}"
                  data-bm-title="${escapeHtml(title)}"
                  data-bm-pillar="${escapeHtml(pm.label)}"
                  data-bm-date="${escapeHtml(dateKey)}"
                  data-bm-target="${escapeHtml(entryId)}"
                  aria-label="${saved ? "Remove bookmark" : "Save item"}"
                >
                  <svg viewBox="0 0 20 20" fill="${saved ? "currentColor" : "none"}"><path d="M5 3.5h10v13.5l-5-3.3-5 3.3V3.5Z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>
                  <span>${saved ? "Saved" : "Save"}</span>
                </button>
              </div>
            </div>
            <div class="entry-body">
              <h3 class="entry-title">${renderInline(title)}</h3>
              <div class="entry-facets">${facetsHtml}</div>
            </div>
          </article>
        `;
      })
      .join("");

    return `
      <section id="${sectionId}" class="brief-section" data-pillar-section="${pKey}" tabindex="-1" style="--pillar-color:${pm.color};--pillar-bg:${pm.bg}">
        <div class="section-header-bar">
          <h2 class="section-heading">
            <span class="pillar-badge-icon" aria-hidden="true">${pm.icon}</span>
            <span>${escapeHtml(displayName)}</span>
          </h2>
          <span class="section-meta-pill">${items.length} items · ~${minRead} min</span>
        </div>
        <div class="pillar-items">${cards}</div>
      </section>
    `;
  }

  function renderQuickHits(sectionTitle, bodyLines, sectionId) {
    const items = [];
    for (const raw of bodyLines) {
      const m = raw.trim().match(/^[-*]\s+(.+)$/);
      if (!m) continue;
      const line = m[1].trim();
      const catMatch = line.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
      if (catMatch) {
        items.push({ cat: stripBold(catMatch[1]).replace(/:$/, "").trim(), text: catMatch[2].trim() });
      } else {
        items.push({ cat: "Brief", text: line });
      }
    }
    if (!items.length) {
      return `<section id="${sectionId}" class="brief-section" tabindex="-1"><div class="section-header-bar"><h2 class="section-heading">${escapeHtml(sectionTitle)}</h2></div><div class="brief-prose">${renderSimpleBlocks(bodyLines)}</div></section>`;
    }
    const html = items
      .map(
        (it) => `<div class="radar-item"><span class="radar-cat">${escapeHtml(it.cat)}</span><span>${renderInline(it.text)}</span></div>`
      )
      .join("");
    return `
      <section id="${sectionId}" class="brief-section" tabindex="-1">
        <div class="section-header-bar">
          <h2 class="section-heading">${escapeHtml(sectionTitle)}</h2>
          <span class="section-meta-pill">${items.length} rapid alerts</span>
        </div>
        <div class="radar-grid">${html}</div>
      </section>
    `;
  }

  function renderCalendar(sectionTitle, bodyLines, sectionId) {
    const tbl = extractTable(bodyLines);
    if (!tbl) {
      return `<section id="${sectionId}" class="brief-section" tabindex="-1"><div class="section-header-bar"><h2 class="section-heading">${escapeHtml(sectionTitle)}</h2></div><div class="brief-prose">${renderSimpleBlocks(bodyLines)}</div></section>`;
    }

    const items = tbl.rows
      .map((cells, idx) => {
        const [dateRaw = "", orgRaw = "", eventRaw = "", whyRaw = ""] = cells;
        const dateStr = stripBold(dateRaw);
        const orgStr = stripBold(orgRaw);
        const eventStr = stripBold(eventRaw);
        const whyStr = stripBold(whyRaw);
        const dt = parseDeadlineDate(dateStr);
        const urg = urgencyBadge(dt);
        return `
          <li class="timeline-item">
            <div class="timeline-when">
              <span class="timeline-date">${escapeHtml(dateStr)}</span>
              <span class="urgency-pill ${urg.cls}">${urg.label}</span>
            </div>
            <div class="timeline-body">
              <div class="timeline-org">${escapeHtml(orgStr)}</div>
              <div class="timeline-event">${renderInline(eventRaw)}</div>
              ${whyRaw ? `<div class="timeline-why">${renderInline(whyRaw)}</div>` : ""}
            </div>
            ${
              dt
                ? `<button type="button" class="ics-btn" data-ics-idx="${idx}" data-ics-date="${dt.getTime()}" data-ics-title="${escapeHtml(eventStr)}" data-ics-org="${escapeHtml(orgStr)}" data-ics-why="${escapeHtml(whyStr)}">
                    <svg viewBox="0 0 20 20" fill="none"><rect x="3" y="4.5" width="14" height="12.5" rx="2" stroke="currentColor" stroke-width="1.6"/><path d="M6.5 2.5v3.5M13.5 2.5v3.5M10 10.5v4M8 12.5h4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
                    <span>Add</span>
                  </button>`
                : ""
            }
          </li>
        `;
      })
      .join("");

    return `
      <section id="${sectionId}" class="brief-section" tabindex="-1">
        <div class="section-header-bar">
          <h2 class="section-heading">${escapeHtml(sectionTitle)}</h2>
          <span class="section-meta-pill">${tbl.rows.length} deadlines</span>
        </div>
        <ol class="timeline">${items}</ol>
      </section>
    `;
  }

  function renderBrief(issue) {
    currentActions = [];
    currentGlanceSummary = [];
    const lines = String(issue.markdown || "").replace(/\r\n/g, "\n").split("\n");
    const sections = [];
    let current = null;

    for (const line of lines) {
      const h2 = line.match(/^##\s+(.+)$/);
      if (h2) {
        if (current) sections.push(current);
        current = { title: h2[1].trim(), lines: [] };
      } else if (current) {
        current.lines.push(line);
      } else if (line.startsWith(">")) {
        current = { title: "", lines: [line], isLeadNote: true };
      } else if (line.trim() && !line.startsWith("# ") && !isHr(line.trim())) {
        current = { title: "Overview", lines: [line] };
      }
    }
    if (current) sections.push(current);

    // First pass: map pillar keys to their generated section IDs for bento links
    const pillarIdMap = {};
    const metaSections = sections.map((sec, idx) => {
      const id = `sec-${idx + 1}-${slugify(sec.title) || "section"}`;
      if (/^[1-7]\.\s+/.test(sec.title)) {
        pillarIdMap[detectPillarKey(sec.title)] = id;
      }
      return { ...sec, id };
    });

    const presentPillars = [];
    metaSections.forEach((sec) => {
      if (/^[1-7]\.\s+/.test(sec.title)) {
        const pk = detectPillarKey(sec.title);
        if (!presentPillars.includes(pk)) presentPillars.push(pk);
      }
    });

    let insertedFilterBar = false;
    const navItems = [];
    const htmlParts = [];

    for (const sec of metaSections) {
      if (sec.isLeadNote) {
        htmlParts.push(renderSimpleBlocks(sec.lines));
        continue;
      }
      if (/^at a glance/i.test(sec.title)) {
        htmlParts.push(renderGlanceBento(sec.title, sec.lines, sec.id, pillarIdMap));
        navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: "" });
        continue;
      }
      if (/^deep-dive spotlight/i.test(sec.title)) {
        htmlParts.push(renderSpotlight(sec.title, sec.lines, sec.id, issue.date_key));
        navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: "#10b981" });
        continue;
      }
      if (/^[1-7]\.\s+/.test(sec.title)) {
        if (!insertedFilterBar) {
          insertedFilterBar = true;
          const chipHtml = presentPillars
            .map(
              (pk) =>
                `<button type="button" class="filter-chip" data-pfilter="${pk}"><span class="chip-dot" style="background:${PILLAR_META[pk].color}"></span>${escapeHtml(PILLAR_META[pk].label)}</button>`
            )
            .join("");
          htmlParts.push(`
            <div class="pillar-filter-bar" role="group" aria-label="Filter by pillar">
              <span class="filter-label">Focus:</span>
              <button type="button" class="filter-chip is-active" data-pfilter="all">All</button>
              ${chipHtml}
              <button type="button" class="filter-chip" data-pfilter="saved">★ Saved</button>
            </div>
          `);
        }
        const pk = detectPillarKey(sec.title);
        htmlParts.push(renderPillar(sec.title, sec.lines, sec.id, issue.date_key));
        navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: PILLAR_META[pk].color });
        continue;
      }
      if (/^quick hits/i.test(sec.title)) {
        htmlParts.push(renderQuickHits(sec.title, sec.lines, sec.id));
        navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: "#64748b" });
        continue;
      }
      if (/^7-day compliance/i.test(sec.title)) {
        htmlParts.push(renderCalendar(sec.title, sec.lines, sec.id));
        navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: "" });
        continue;
      }
      htmlParts.push(`<section id="${sec.id}" class="brief-section" tabindex="-1"><div class="section-header-bar"><h2 class="section-heading">${escapeHtml(sec.title)}</h2></div><div class="brief-prose">${renderSimpleBlocks(sec.lines)}</div></section>`);
      navItems.push({ id: sec.id, label: shortNavLabel(sec.title), dot: "" });
    }

    el.article.innerHTML = htmlParts.join("");
    buildQuickJumpNav(navItems);
    renderActionablesView();
    syncCheckUI();
    syncBookmarkUI();
  }

  /* ---------------- Focused Actionables View ---------------- */
  function renderActionablesView() {
    if (!activeIssue) return;
    const dk = activeIssue.date_key;
    const total = currentActions.length;
    const done = currentActions.filter((a) => isChecked(dk, a.id)).length;
    const pct = total ? Math.round((done / total) * 100) : 0;

    const groups = new Map();
    currentActions.forEach((a) => {
      if (!groups.has(a.group)) groups.set(a.group, []);
      groups.get(a.group).push(a);
    });

    const groupsHtml = Array.from(groups.entries())
      .map(([group, list]) => {
        const itemsHtml = list
          .map((a) => {
            const checked = isChecked(dk, a.id);
            return `
              <label class="checklist-card ${checked ? "is-done" : ""}" data-action-id="${a.id}">
                <input type="checkbox" ${checked ? "checked" : ""} data-check-id="${a.id}" />
                <div>
                  <div class="checklist-card-title">${escapeHtml(a.title)}</div>
                  <div class="checklist-card-desc">${escapeHtml(a.text)}</div>
                </div>
              </label>
            `;
          })
          .join("");
        return `<div class="checklist-group"><h3 class="checklist-group-title">${escapeHtml(group)} · ${list.length}</h3><div class="checklist-stack">${itemsHtml}</div></div>`;
      })
      .join("");

    el.actionablesView.innerHTML = `
      <div class="actionables-header">
        <div style="flex:1;min-inline-size:220px;">
          <h2 style="margin:0;font-family:var(--font-serif);font-size:1.45rem;">Today’s CA Action Checklist</h2>
          <div style="font-size:0.86rem;color:var(--ink-muted);margin-block-start:2px;">${done} of ${total} completed (${pct}%) — saved automatically in this browser</div>
          <div class="actionables-bar-track"><div class="actionables-bar-fill" style="width:${pct}%"></div></div>
        </div>
        <button type="button" class="reset-btn" id="reset-checks-btn">Reset checks</button>
      </div>
      ${groupsHtml || '<div class="empty-state">No action items found for this briefing.</div>'}
    `;
  }

  function syncCheckUI() {
    if (!activeIssue) return;
    const dk = activeIssue.date_key;
    const total = currentActions.length;
    const done = currentActions.filter((a) => isChecked(dk, a.id)).length;
    const pct = total ? Math.round((done / total) * 100) : 0;
    const circ = 125.66;
    if (el.ringFg) el.ringFg.style.strokeDashoffset = String(circ * (1 - pct / 100));
    if (el.ringPct) el.ringPct.textContent = `${pct}%`;
    if (el.trackerSummary) el.trackerSummary.textContent = `${done} of ${total} actions done`;
    const playCount = currentActions.filter((a) => a.group === "Spotlight Playbook").length;
    const pillarCount = total - playCount;
    if (el.trackerBreakdown) el.trackerBreakdown.textContent = `${pillarCount} pillar checks · ${playCount} playbook`;
    if (el.modeActionCount) el.modeActionCount.textContent = String(Math.max(0, total - done));

    document.querySelectorAll("[data-check-id]").forEach((cb) => {
      const id = cb.getAttribute("data-check-id");
      const checked = isChecked(dk, id);
      cb.checked = checked;
      cb.closest("[data-action-id]")?.classList.toggle("is-done", checked);
    });

    if (currentMode === "actions") renderActionablesView();
  }

  function syncBookmarkUI() {
    if (el.savedCountPill) el.savedCountPill.textContent = String(bookmarks.length);
    document.querySelectorAll("[data-bm-btn]").forEach((btn) => {
      const key = btn.getAttribute("data-bm-btn");
      const saved = isBookmarked(key);
      btn.classList.toggle("is-saved", saved);
      btn.setAttribute("aria-label", saved ? "Remove bookmark" : "Save item");
      const svg = btn.querySelector("svg");
      if (svg) svg.setAttribute("fill", saved ? "currentColor" : "none");
      const span = btn.querySelector("span");
      if (span) span.textContent = saved ? "Saved" : "Save";
    });
    renderDrawerSaved();
  }

  /* ---------------- Mode switch ---------------- */
  function setMode(mode) {
    currentMode = mode === "actions" ? "actions" : "full";
    const isActions = currentMode === "actions";
    el.modeFull.classList.toggle("is-active", !isActions);
    el.modeFull.setAttribute("aria-selected", String(!isActions));
    el.modeActions.classList.toggle("is-active", isActions);
    el.modeActions.setAttribute("aria-selected", String(isActions));
    el.article.hidden = isActions;
    el.pillarNavWrap.hidden = isActions;
    el.actionablesView.hidden = !isActions;
    if (el.heroActionsBtn) {
      el.heroActionsBtn.textContent = isActions ? "Back to brief" : "Open checklist";
    }
    if (isActions) renderActionablesView();
    window.scrollTo({ top: 0, behavior: "auto" });
    syncStickyOffsets();
  }

  el.modeFull.addEventListener("click", () => setMode("full"));
  el.modeActions.addEventListener("click", () => setMode("actions"));
  el.heroActionsBtn?.addEventListener("click", () => setMode(currentMode === "actions" ? "full" : "actions"));

  /* ---------------- Copy Executive Summary ---------------- */
  function copyExecutiveSummary() {
    if (!activeIssue) return;
    const lines = [
      `CA Daily Brief — ${activeIssue.date_label || activeIssue.date_key}`,
      activeIssue.spotlight_title ? `Spotlight: ${activeIssue.spotlight_title}` : "",
      "",
      "At a Glance:",
      ...currentGlanceSummary.map((g) => `• ${g.pillar}: ${g.dev} (${g.metric})`),
      "",
      `Top Actions (${currentActions.length}):`,
      ...currentActions.slice(0, 5).map((a) => `□ [${a.group}] ${a.title}`),
      "",
      `Read online: ${window.location.href.split("#")[0]}`,
    ].filter((l, i, arr) => !(l === "" && arr[i - 1] === ""));
    const text = lines.join("\n");
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(() => showToast("Executive summary copied")).catch(() => showToast("Copy failed"));
    } else {
      showToast("Clipboard unavailable on this browser");
    }
  }

  el.copyBtn?.addEventListener("click", copyExecutiveSummary);
  el.heroCopyBtn?.addEventListener("click", copyExecutiveSummary);

  /* ---------------- Event Delegation (checks, bookmarks, filter chips, .ics) ---------------- */
  document.addEventListener("change", (event) => {
    const cb = event.target.closest("[data-check-id]");
    if (cb && activeIssue) {
      toggleCheck(activeIssue.date_key, cb.getAttribute("data-check-id"));
    }
  });

  document.addEventListener("click", (event) => {
    const bm = event.target.closest("[data-bm-btn]");
    if (bm) {
      toggleBookmark({
        key: bm.getAttribute("data-bm-btn"),
        title: bm.getAttribute("data-bm-title"),
        pillar: bm.getAttribute("data-bm-pillar"),
        date_key: bm.getAttribute("data-bm-date"),
        targetId: bm.getAttribute("data-bm-target"),
      });
      return;
    }

    const chip = event.target.closest("[data-pfilter]");
    if (chip) {
      activePillarFilter = chip.getAttribute("data-pfilter");
      document.querySelectorAll("[data-pfilter]").forEach((c) => c.classList.toggle("is-active", c === chip));
      applyFilters();
      return;
    }

    const icsBtn = event.target.closest("[data-ics-idx]");
    if (icsBtn) {
      const dt = new Date(Number(icsBtn.getAttribute("data-ics-date")));
      downloadIcs(
        icsBtn.getAttribute("data-ics-title"),
        icsBtn.getAttribute("data-ics-org"),
        icsBtn.getAttribute("data-ics-why"),
        dt
      );
      return;
    }

    if (event.target.closest("#reset-checks-btn") && activeIssue) {
      resetIssueChecks(activeIssue.date_key);
      return;
    }

    const playLi = event.target.closest(".playbook-item");
    if (playLi && event.target.tagName !== "INPUT" && activeIssue) {
      toggleCheck(activeIssue.date_key, playLi.getAttribute("data-action-id"));
    }
  });

  /* ---------------- Quick-jump Scrollspy ---------------- */
  function buildQuickJumpNav(navItems) {
    el.pillarNav.innerHTML = navItems
      .map(
        (item, idx) =>
          `<a href="#${item.id}"${idx === 0 ? ' aria-current="true"' : ""}>${item.dot ? `<span class="nav-dot" style="background:${item.dot}"></span>` : ""}${escapeHtml(item.label)}</a>`
      )
      .join("");

    if (scrollSpyObserver) {
      scrollSpyObserver.disconnect();
      scrollSpyObserver = null;
    }
    const links = Array.from(el.pillarNav.querySelectorAll("a"));
    const sectionEls = navItems.map((n) => document.getElementById(n.id)).filter(Boolean);

    if (window.CSS && CSS.supports("scroll-target-group", "auto")) {
      const syncAria = () => {
        const cur = el.pillarNav.querySelector("a:target-current");
        if (!cur) return;
        links.forEach((l) => l.setAttribute("aria-current", l === cur ? "true" : "false"));
        if (mobileMQ.matches && typeof cur.scrollIntoView === "function") {
          cur.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
        }
      };
      syncAria();
      document.removeEventListener("scrollend", syncAria);
      document.addEventListener("scrollend", syncAria, { passive: true });
      return;
    }

    if (links[0]) links[0].classList.add("target-current");
    scrollSpyObserver = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const href = `#${entry.target.id}`;
          links.forEach((l) => {
            const active = l.getAttribute("href") === href;
            l.classList.toggle("target-current", active);
            l.setAttribute("aria-current", active ? "true" : "false");
            if (active && mobileMQ.matches && typeof l.scrollIntoView === "function") {
              l.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
            }
          });
        }
      },
      { rootMargin: "-15% 0px -70% 0px", threshold: 0 }
    );
    sectionEls.forEach((s) => scrollSpyObserver.observe(s));
  }

  /* ---------------- Combined Pillar Filter + Live Search ---------------- */
  function clearHighlights(root) {
    root.querySelectorAll("mark.search-hit").forEach((mark) => {
      const p = mark.parentNode;
      if (!p) return;
      p.replaceChild(document.createTextNode(mark.textContent || ""), mark);
      p.normalize();
    });
  }

  function highlightMatches(root, qLower) {
    let count = 0;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        const tag = node.parentElement ? node.parentElement.tagName : "";
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "MARK") return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    const nodes = [];
    let cur;
    while ((cur = walker.nextNode())) nodes.push(cur);
    for (const node of nodes) {
      const text = node.nodeValue;
      const lower = text.toLowerCase();
      let idx = lower.indexOf(qLower);
      if (idx === -1) continue;
      const frag = document.createDocumentFragment();
      let cursor = 0;
      while (idx !== -1) {
        if (idx > cursor) frag.appendChild(document.createTextNode(text.slice(cursor, idx)));
        const mk = document.createElement("mark");
        mk.className = "search-hit";
        mk.textContent = text.slice(idx, idx + qLower.length);
        frag.appendChild(mk);
        count += 1;
        cursor = idx + qLower.length;
        idx = lower.indexOf(qLower, cursor);
      }
      if (cursor < text.length) frag.appendChild(document.createTextNode(text.slice(cursor)));
      node.parentNode.replaceChild(frag, node);
    }
    return count;
  }

  function applyFilters() {
    const query = el.searchInput.value.trim().toLowerCase();
    clearHighlights(el.article);

    const pillarSections = el.article.querySelectorAll("[data-pillar-section]");
    pillarSections.forEach((sec) => {
      const pk = sec.getAttribute("data-pillar-section");
      const entries = Array.from(sec.querySelectorAll(".entry"));
      let visible = 0;
      entries.forEach((entry) => {
        const bmKey = entry.getAttribute("data-bm-key");
        const pillarOk =
          activePillarFilter === "all"
            ? true
            : activePillarFilter === "saved"
              ? isBookmarked(bmKey)
              : pk === activePillarFilter;
        const queryOk = !query || entry.textContent.toLowerCase().includes(query);
        const show = pillarOk && queryOk;
        entry.classList.toggle("is-filtered-out", !show);
        if (show) visible += 1;
      });
      sec.classList.toggle("section-is-hidden", visible === 0);
    });

    if (query) {
      const hits = highlightMatches(el.article, query);
      el.searchCount.textContent = `${hits} match${hits === 1 ? "" : "es"}`;
    } else {
      el.searchCount.textContent = "";
    }
  }

  function openSearchBar() {
    if (el.searchBar.hidden) {
      el.searchBar.hidden = false;
      el.searchToggle.setAttribute("aria-expanded", "true");
    }
    el.searchInput.focus();
    el.searchInput.select();
    syncStickyOffsets();
  }

  function closeSearchBar() {
    el.searchInput.value = "";
    el.searchBar.hidden = true;
    el.searchToggle.setAttribute("aria-expanded", "false");
    applyFilters();
    syncStickyOffsets();
  }

  el.searchToggle?.addEventListener("click", () => {
    if (el.searchBar.hidden) openSearchBar();
    else closeSearchBar();
  });
  el.searchClear?.addEventListener("click", closeSearchBar);

  let sTimer = null;
  el.searchInput?.addEventListener("input", () => {
    clearTimeout(sTimer);
    sTimer = setTimeout(applyFilters, 70);
  });

  /* ---------------- Archive & Bookmarks Drawer ---------------- */
  function renderDrawerArchive() {
    el.panelArchive.innerHTML = issues
      .slice(0, 60)
      .map((issue) => {
        const isCurrent = activeIssue && issue.date_key === activeIssue.date_key;
        const words = issue.word_count || 0;
        const checkedCount = Object.keys(getIssueChecks(issue.date_key)).length;
        return `
          <button type="button" class="archive-item ${isCurrent ? "is-current" : ""}" data-select-issue="${escapeHtml(issue.date_key)}">
            <div class="archive-item-top">
              <span>${escapeHtml(formatShortDate(issue))}${issue.is_sample ? " · Sample" : ""}</span>
              ${checkedCount ? `<span>${checkedCount} done</span>` : ""}
            </div>
            <div class="archive-item-title">${escapeHtml(issue.spotlight_title || issue.date_label || "Daily Briefing")}</div>
            <div class="archive-item-meta">${words.toLocaleString("en-IN")} words · ${issue.sources?.length || 0} sources</div>
          </button>
        `;
      })
      .join("");
  }

  function renderDrawerSaved() {
    if (!bookmarks.length) {
      el.panelSaved.innerHTML = '<div class="empty-state" style="padding:24px 16px;">No saved items yet. Click <strong>Save</strong> on any briefing entry to bookmark it here.</div>';
      return;
    }
    el.panelSaved.innerHTML = bookmarks
      .map(
        (b) => `
          <div class="saved-item">
            <div class="saved-item-top">
              <span>${escapeHtml(b.pillar || "Saved")} · ${escapeHtml(b.date_key || "")}</span>
              <button type="button" class="saved-jump-btn" data-remove-bm="${escapeHtml(b.key)}">Remove</button>
            </div>
            <div class="saved-item-title">${escapeHtml(b.title)}</div>
            <button type="button" class="saved-jump-btn" data-jump-bm-date="${escapeHtml(b.date_key)}" data-jump-bm-target="${escapeHtml(b.targetId)}">Open item →</button>
          </div>
        `
      )
      .join("");
  }

  function setDrawerTab(tab) {
    const isSaved = tab === "saved";
    el.tabArchive.classList.toggle("is-active", !isSaved);
    el.tabArchive.setAttribute("aria-selected", String(!isSaved));
    el.tabSaved.classList.toggle("is-active", isSaved);
    el.tabSaved.setAttribute("aria-selected", String(isSaved));
    el.panelArchive.hidden = isSaved;
    el.panelSaved.hidden = !isSaved;
  }

  el.archiveBtn?.addEventListener("click", () => {
    renderDrawerArchive();
    renderDrawerSaved();
    if (typeof el.drawer.showModal === "function") el.drawer.showModal();
    else el.drawer.setAttribute("open", "");
  });
  el.drawerClose?.addEventListener("click", () => el.drawer.close());
  el.tabArchive?.addEventListener("click", () => setDrawerTab("archive"));
  el.tabSaved?.addEventListener("click", () => setDrawerTab("saved"));

  el.drawer?.addEventListener("click", (event) => {
    if (event.target === el.drawer) el.drawer.close();
    const sel = event.target.closest("[data-select-issue]");
    if (sel) {
      const found = issues.find((i) => i.date_key === sel.getAttribute("data-select-issue"));
      if (found) {
        renderIssue(found);
        setMode("full");
      }
      el.drawer.close();
      return;
    }
    const rm = event.target.closest("[data-remove-bm]");
    if (rm) {
      const key = rm.getAttribute("data-remove-bm");
      bookmarks = bookmarks.filter((b) => b.key !== key);
      writeJson(STORAGE.bookmarks, bookmarks);
      syncBookmarkUI();
      return;
    }
    const jp = event.target.closest("[data-jump-bm-target]");
    if (jp) {
      const dKey = jp.getAttribute("data-jump-bm-date");
      const targetId = jp.getAttribute("data-jump-bm-target");
      const found = issues.find((i) => i.date_key === dKey);
      if (found && (!activeIssue || activeIssue.date_key !== dKey)) renderIssue(found);
      setMode("full");
      el.drawer.close();
      setTimeout(() => document.getElementById(targetId)?.scrollIntoView({ behavior: "smooth" }), 80);
    }
  });

  /* ---------------- Print ---------------- */
  el.printBtn?.addEventListener("click", () => {
    const wasOpen = el.sourcesDrawer.open;
    if (!el.sourcesDrawer.hidden) el.sourcesDrawer.open = true;
    window.print();
    if (!wasOpen) {
      window.addEventListener("afterprint", () => (el.sourcesDrawer.open = false), { once: true });
    }
  });

  /* ---------------- Keyboard Shortcuts ---------------- */
  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "");
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openSearchBar();
    } else if (!typing && e.key === "/") {
      e.preventDefault();
      openSearchBar();
    } else if (!typing && e.key.toLowerCase() === "a") {
      setMode(currentMode === "actions" ? "full" : "actions");
    } else if (e.key === "Escape" && !el.searchBar.hidden) {
      closeSearchBar();
    }
  });

  /* ---------------- Render Sources & Issue ---------------- */
  function renderSources(sources) {
    const valid = Array.isArray(sources) ? sources.filter((s) => s?.url && /^https?:\/\//i.test(s.url)) : [];
    if (!valid.length) {
      el.sourcesDrawer.hidden = true;
      return;
    }
    el.sourcesCount.textContent = String(valid.length);
    el.sourcesList.innerHTML = valid
      .map((s) => {
        let dom = "";
        try {
          dom = new URL(s.url).hostname.replace(/^www\./, "");
        } catch {}
        return `<li><a href="${escapeHtml(sanitizeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.title || dom)}</a>${dom ? `<span class="source-domain">(${escapeHtml(dom)})</span>` : ""}</li>`;
      })
      .join("");
    el.sourcesDrawer.hidden = false;
  }

  function renderIssue(issue) {
    activeIssue = issue;
    if (!issue) {
      el.article.innerHTML = '<div class="empty-state">No briefing issues found yet.</div>';
      el.sourcesDrawer.hidden = true;
      return;
    }
    const words = Number(issue.word_count) || String(issue.markdown || "").trim().split(/\s+/).length;
    const mins = Math.max(1, Math.round(words / 225));
    const dateLabel = issue.date_label || issue.date_key || "Latest Issue";

    el.metaDate.textContent = dateLabel;
    el.metaReadtime.textContent = `${mins} min read`;
    el.metaWords.textContent = `${words.toLocaleString("en-IN")} words`;
    el.metaUpdated.textContent = issue.generated_at ? `Updated ${issue.generated_at}` : "";
    el.archiveBtnLabel.textContent = formatShortDate(issue);
    el.sampleBadge.hidden = !issue.is_sample;
    el.brandTag.textContent = formatShortDate(issue);

    el.heroTitle.textContent = keepAcronymsTogether(issue.spotlight_title || `Morning Briefing — ${dateLabel}`);
    el.heroSubtitle.textContent = `Executive briefing covering Indian & US macro, equity markets, tax & regulatory shifts, accounting standards, and property cues — distilled into checkable client actions.`;
    el.footerModel.textContent = `${issue.model || "Automated brief"} · Issue ${issue.date_key || "—"}`;

    renderMarketPulse(issue);
    renderBrief(issue);
    renderSources(issue.sources);
    activePillarFilter = "all";
    applyFilters();
    syncStickyOffsets();
  }

  function init() {
    issues.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
    renderIssue(issues[0] || null);

    if (/^https?:$/.test(window.location.protocol)) {
      fetch("data/issues.json", { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((fresh) => {
          if (!Array.isArray(fresh) || !fresh.length) return;
          fresh.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
          if (
            !activeIssue ||
            fresh[0].date_key !== activeIssue.date_key ||
            fresh[0].generated_at !== activeIssue.generated_at
          ) {
            issues = fresh;
            renderIssue(fresh[0]);
          }
        })
        .catch(() => {});
    }
  }

  init();
})();
