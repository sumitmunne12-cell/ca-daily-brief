(function () {
  "use strict";

  const el = {
    siteHeader: document.getElementById("site-header"),
    navWrap: document.getElementById("pillar-nav-wrap"),
    progress: document.getElementById("reading-progress"),
    archivePrev: document.getElementById("archive-prev"),
    archiveSelect: document.getElementById("archive-select"),
    archiveNext: document.getElementById("archive-next"),
    searchToggle: document.getElementById("search-toggle"),
    searchBar: document.getElementById("search-bar"),
    searchInput: document.getElementById("search-input"),
    searchCount: document.getElementById("search-count"),
    searchClear: document.getElementById("search-clear"),
    themeToggle: document.getElementById("theme-toggle"),
    printBtn: document.getElementById("print-btn"),
    tickerWrap: document.getElementById("ticker-wrap"),
    tickerRow: document.getElementById("ticker-row"),
    regimeStrip: document.getElementById("regime-strip"),
    pillarNav: document.getElementById("pillar-nav"),
    metaDate: document.getElementById("meta-date"),
    metaReadtime: document.getElementById("meta-readtime"),
    metaWords: document.getElementById("meta-words"),
    metaUpdated: document.getElementById("meta-updated"),
    sampleBadge: document.getElementById("sample-badge"),
    heroSubtitle: document.getElementById("hero-subtitle"),
    article: document.getElementById("issue-article"),
    editionNote: document.getElementById("edition-note"),
    checksDrawer: document.getElementById("checks-drawer"),
    checksCount: document.getElementById("checks-count"),
    checksList: document.getElementById("checks-list"),
    sourcesDrawer: document.getElementById("sources-drawer"),
    sourcesCount: document.getElementById("sources-count"),
    sourcesList: document.getElementById("sources-list"),
    libraryDrawer: document.getElementById("library-drawer"),
    libraryCount: document.getElementById("library-count"),
    librarySearch: document.getElementById("library-search"),
    libraryBodyFilter: document.getElementById("library-body-filter"),
    libraryFilter: document.getElementById("library-filter"),
    libraryList: document.getElementById("library-list"),
    footerModel: document.getElementById("footer-model"),
  };

  let indexEntries = Array.isArray(window.CA_BRIEF_INDEX) ? [...window.CA_BRIEF_INDEX] : [];
  const issueCache = new Map();
  if (window.CA_BRIEF_LATEST && window.CA_BRIEF_LATEST.date_key) {
    issueCache.set(window.CA_BRIEF_LATEST.date_key, window.CA_BRIEF_LATEST);
  }
  let activeIssue = null;
  let observer = null;
  let scrollEndHandler = null;

  /* ---------------- Theme ---------------- */
  const colorMeta = document.querySelector('meta[name="color-scheme"]');
  const themeColorLightMeta = document.querySelector('meta[name="theme-color"][media*="light"]');
  const themeColorDarkMeta = document.querySelector('meta[name="theme-color"][media*="dark"]');
  const darkMQ = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredScheme() {
    try {
      const v = localStorage.getItem("color-scheme");
      return v === "light" || v === "dark" ? v : null;
    } catch {
      return null;
    }
  }
  function syncThemeColor(v) {
    const lightHex = "#FCFCFB";
    const darkHex = "#101216";
    if (v === "dark") {
      if (themeColorLightMeta) themeColorLightMeta.content = darkHex;
      if (themeColorDarkMeta) themeColorDarkMeta.content = darkHex;
    } else if (v === "light") {
      if (themeColorLightMeta) themeColorLightMeta.content = lightHex;
      if (themeColorDarkMeta) themeColorDarkMeta.content = lightHex;
    } else {
      if (themeColorLightMeta) themeColorLightMeta.content = lightHex;
      if (themeColorDarkMeta) themeColorDarkMeta.content = darkHex;
    }
  }
  function applyScheme(v) {
    const norm = v === "light" || v === "dark" ? v : null;
    if (colorMeta) colorMeta.content = norm || "light dark";
    syncThemeColor(norm);
  }
  applyScheme(getStoredScheme());

  el.themeToggle.addEventListener("click", () => {
    const rendered = getStoredScheme() || (darkMQ.matches ? "dark" : "light");
    const target = rendered === "dark" ? "light" : "dark";
    const sys = darkMQ.matches ? "dark" : "light";
    try {
      if (target === sys) {
        localStorage.removeItem("color-scheme");
        applyScheme(null);
      } else {
        localStorage.setItem("color-scheme", target);
        applyScheme(target);
      }
    } catch {
      applyScheme(target);
    }
  });
  window.addEventListener("storage", (e) => {
    if (e.key === "color-scheme") applyScheme(e.newValue);
  });

  /* ---------------- Reading progress & sticky offsets ---------------- */
  if (!window.CSS || !CSS.supports("animation-timeline", "scroll()")) {
    const onScroll = () => {
      const scrollable = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      el.progress.style.transform = `scaleX(${Math.min(1, Math.max(0, window.scrollY / scrollable))})`;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    onScroll();
  }

  const mobileMQ = window.matchMedia("(max-width: 720px)");
  function syncOffsets() {
    const h = mobileMQ.matches ? 0 : el.siteHeader?.offsetHeight || 0;
    const n = el.navWrap?.offsetHeight || 0;
    document.documentElement.style.setProperty("--header-h", `${h}px`);
    document.documentElement.style.setProperty("--scroll-pad", `${h + n + 14}px`);
  }
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(syncOffsets);
    if (el.siteHeader) ro.observe(el.siteHeader);
    if (el.navWrap) ro.observe(el.navWrap);
  }
  window.addEventListener("resize", syncOffsets, { passive: true });

  /* ---------------- Safe HTML / Markdown helpers ---------------- */
  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function sanitizeUrl(raw) {
    const u = String(raw || "").trim();
    return /^(https?:\/\/|mailto:)/i.test(u) ? u : "#";
  }

  function stripBold(text) {
    return String(text || "").replace(/\*\*/g, "").replace(/\*/g, "").trim();
  }

  function replaceMarkdownLinks(raw, replacer) {
    const s = String(raw || "");
    let out = "";
    let i = 0;
    while (i < s.length) {
      if (s[i] === "[") {
        const closeB = s.indexOf("]", i + 1);
        if (closeB !== -1 && closeB + 1 < s.length && s[closeB + 1] === "(") {
          const urlStart = closeB + 2;
          let j = urlStart;
          let depth = 1;
          while (j < s.length && depth > 0) {
            const ch = s[j];
            if (ch === "(") depth += 1;
            else if (ch === ")") {
              depth -= 1;
              if (depth === 0) break;
            } else if (/\s/.test(ch) && depth === 1) {
              break;
            }
            j += 1;
          }
          if (depth === 0 && j > urlStart) {
            const label = s.slice(i + 1, closeB);
            const url = s.slice(urlStart, j).trim();
            out += replacer(label, url);
            i = j + 1;
            continue;
          }
        }
      }
      out += s[i];
      i += 1;
    }
    return out;
  }

  function renderInline(raw) {
    // Unwrap backticks around markdown citations so legacy issues don't render monospace chips
    const unwrapped = String(raw || "").replace(/`(\s*\[[^\]]+\]\([^)]+\)(?:\s*[,;·]\s*\[[^\]]+\]\([^)]+\))*\s*)`/g, "$1");
    const links = [];
    let t = replaceMarkdownLinks(unwrapped, (label, url) => {
      const safe = sanitizeUrl(url);
      const token = `\u0000L${links.length}\u0000`;
      const attrs = safe === "#" ? "" : ' target="_blank" rel="noopener noreferrer"';
      links.push(`<a href="${escapeHtml(safe)}"${attrs}>${escapeHtml(label)}</a>`);
      return token;
    });
    t = escapeHtml(t)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");
    return t.replace(/\u0000L(\d+)\u0000/g, (_, idx) => links[Number(idx)] || "");
  }

  /* Keep one link per run of sentences that share a source, and none when the whole
     entry rests on its headline source. Also drops "Market Snapshot" attributions. */
  function bodyUrls(text) {
    const urls = [];
    replaceMarkdownLinks(text, (_, url) => (urls.push(url), ""));
    return urls;
  }
  function tidyCitations(text, hideAll) {
    const links = [];
    const tokenised = replaceMarkdownLinks(text, (label, url) => {
      links.push({ label, url });
      return `\u0001${links.length - 1}\u0001`;
    });
    const date = "(?:\\d{1,2} [A-Z][a-z]{2} \\d{4}\\s*·\\s*)?";
    const cite = new RegExp(`\\s*(?:\\(${date}\\u0001(\\d+)\\u0001\\)|${date}\\u0001(\\d+)\\u0001)`, "g");
    return tokenised
      .replace(cite, (match, a, b, offset) => {
        const i = Number(a ?? b);
        const next = links[i + 1];
        const inSentence = /\b(?:to|by|from|per|in|via|at|of|and)$/i.test(tokenised.slice(0, offset));
        if (!inSentence && (hideAll || (next && next.url === links[i].url))) return "";
        return ` [${links[i].label}](${links[i].url})`;
      })
      .replace(/(?<!\b(?:the|from|per|in))\s+\(?Market Snapshot\)?(?=[.,;)]|$)/gi, "")
      .replace(/(?:\s*,)+(?=\s*[.,;])/g, "");
  }

  function slugify(s) {
    return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  }

  function keepAcronyms(text) {
    return String(text || "")
      .replace(/\bInd AS (\d+)/g, "Ind\u00a0AS\u00a0$1")
      .replace(/\bFY (\d{4}-\d{2})/g, "FY\u00a0$1");
  }

  function isHr(line) {
    return /^(-{3,}|\*{3,}|_{3,})$/.test(line.trim());
  }
  function isSep(line) {
    return /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(line.trim());
  }
  function splitRow(line) {
    let t = line.trim();
    if (t.startsWith("|")) t = t.slice(1);
    if (t.endsWith("|")) t = t.slice(0, -1);
    return t.split("|").map((c) => c.trim());
  }
  function extractTable(lines) {
    for (let i = 0; i < lines.length; i += 1) {
      if (lines[i].includes("|") && i + 1 < lines.length && isSep(lines[i + 1])) {
        const headers = splitRow(lines[i]);
        const rows = [];
        for (let j = i + 2; j < lines.length && lines[j].trim().includes("|"); j += 1) {
          rows.push(splitRow(lines[j]));
        }
        return { headers, rows };
      }
    }
    return null;
  }

  function cleanBrackets(text) {
    return String(text || "").replace(/^\[+|\]+$/g, "").replace(/\s+/g, " ").trim();
  }

  function extractTrailingParens(str) {
    const s = String(str || "").trim();
    if (!s.endsWith(")")) return null;
    let depth = 0;
    for (let i = s.length - 1; i >= 0; i -= 1) {
      if (s[i] === ")") depth += 1;
      else if (s[i] === "(") {
        depth -= 1;
        if (depth === 0) {
          return {
            before: s.slice(0, i).trim(),
            inner: s.slice(i + 1, -1).trim(),
          };
        }
      }
    }
    return null;
  }

  function looksLikeRef(text) {
    return /\]\(https?:\/\//i.test(text) || /\[S\d+\]/.test(text) || /·|\b\d{1,2}\s+[A-Za-z]{3}\s+\d{4}\b|\b\d{4}-\d{2}-\d{2}\b/.test(text);
  }

  function parseItemHeading(text) {
    const clean = String(text || "").trim().replace(/:$/, "").trim();
    let title = clean;
    let ref = "";

    // Case 1: **Title** (Date · [Source](url))
    if (clean.startsWith("**")) {
      const closeBold = clean.indexOf("**", 2);
      if (closeBold !== -1) {
        const afterBold = clean.slice(closeBold + 2).trim().replace(/:$/, "").trim();
        const innerBold = clean.slice(2, closeBold).trim().replace(/:$/, "").trim();
        if (afterBold) {
          const paren = extractTrailingParens(afterBold);
          if (paren && !paren.before) {
            title = innerBold;
            ref = paren.inner;
          } else {
            title = `${innerBold} ${afterBold}`.trim();
          }
        } else {
          title = innerBold;
        }
      }
    } else {
      title = clean.replace(/\*\*/g, "").trim();
    }

    // Case 2: **Title (Date · [Source](url))** (or trailing ref nested inside bold title)
    if (!ref) {
      const paren = extractTrailingParens(title);
      if (paren && paren.before && paren.inner.length >= 3 && looksLikeRef(paren.inner)) {
        title = paren.before;
        ref = paren.inner;
      }
    }

    // Fallback: if a raw Markdown link still sits at the end of title without outer parens, move it into ref
    if (!ref && /\]\(https?:\/\//i.test(title)) {
      const linkChunks = [];
      const stripped = replaceMarkdownLinks(title, (label, url) => {
        linkChunks.push(`[${label}](${url})`);
        return "";
      })
        .replace(/[·,\s]+$/, "")
        .replace(/\(\s*\)$/, "")
        .trim();
      if (stripped && linkChunks.length) {
        title = stripped;
        ref = linkChunks.join(" · ");
      }
    }

    return {
      title: cleanBrackets(title.replace(/\*\*/g, "")),
      ref: ref.replace(/\s+/g, " ").trim(),
    };
  }

  function formatShortDate(issue) {
    const m = String(issue?.date_key || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (m) {
      return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])).toLocaleDateString("en-GB", {
        weekday: "short",
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
    }
    return issue?.date_label || issue?.date_key || "Issue";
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
    if (/^6\.\s*accounting/i.test(heading)) return "Accounting";
    if (/^(5|7)\.\s*real estate/i.test(heading)) return "Real Estate";
    if (/^quick hits/i.test(heading)) return "Radar";
    if (/calendar/i.test(heading)) return "Calendar";
    return heading.length > 18 ? heading.slice(0, 16).trim() + "…" : heading;
  }

  /* ---------------- Flat 1-line Market Ticker ---------------- */
  function renderTicker(issue) {
    const pulse = Array.isArray(issue?.market_pulse) ? issue.market_pulse : [];
    const flows = Array.isArray(issue?.meta?.india_flows) ? issue.meta.india_flows : [];
    if (!pulse.length && !flows.length) {
      el.tickerWrap.hidden = true;
      return;
    }
    const items = pulse.map((m) => {
      const pct = Number(m.change_pct || 0);
      const sign = pct > 0 ? "+" : "";
      const bps = Math.round(Number(m.change || 0) * 100);
      const move = m.suffix === "%" ? `${bps > 0 ? "+" : ""}${bps} bps` : `${sign}${pct.toFixed(2)}%`;
      const cls = Math.abs(pct) < 0.01 ? "is-flat" : pct > 0 ? "is-up" : "is-down";
      const val = `${m.prefix || ""}${Number(m.price).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${m.suffix || ""}`;
      return `<span class="ticker-item" title="${escapeHtml(m.as_of || "")}"><span class="ticker-name">${escapeHtml(m.label)}</span><span class="ticker-val">${escapeHtml(val)}</span><span class="ticker-chg ${cls}">${move}</span></span>`;
    });
    flows.forEach((f) => {
      const net = Number(f.net_cr || 0);
      const cls = Math.abs(net) < 0.01 ? "is-flat" : net > 0 ? "is-up" : "is-down";
      const label = /fii|fpi/i.test(f.category) ? "FII" : /dii/i.test(f.category) ? "DII" : String(f.category || "Flow");
      const val = `${net >= 0 ? "+" : "-"}₹${Math.abs(Math.round(net)).toLocaleString("en-IN")} Cr`;
      items.push(`<span class="ticker-item"><span class="ticker-name">${escapeHtml(label)}</span><span class="ticker-chg ${cls}">${escapeHtml(val)}</span></span>`);
    });
    el.tickerRow.innerHTML = items.join("");
    el.tickerWrap.hidden = false;

    if (el.regimeStrip) {
      const regParts = [];
      const nifty = pulse.find((m) => m.id === "nifty");
      if (nifty?.as_of) regParts.push(`Nifty ${nifty.session === "live" ? "live" : "as of"} ${nifty.as_of.replace(/^(\d{2} \w{3}) \d{4}/, "$1")}`);
      pulse.forEach((m) => {
        const short = m.label.replace(" (oz)", "").replace(" Yield", "").replace(" Index", "");
        if (m.chg_30d_bps != null) {
          const s = m.chg_30d_bps > 0 ? "+" : "";
          regParts.push(`${short} 30d ${s}${m.chg_30d_bps} bps`);
        } else if (m.chg_30d_pct != null && ["nifty", "sp500", "usdinr", "brent", "gold"].includes(m.id)) {
          const s = m.chg_30d_pct > 0 ? "+" : "";
          regParts.push(`${short} 30d ${s}${Number(m.chg_30d_pct).toFixed(1)}%`);
        }
      });
      const flowReg = issue?.meta?.regime || {};
      ["FII", "DII"].forEach((k) => {
        const r = flowReg[k];
        if (r && r.days >= 2) {
          const v = Number(r.net_5d_cr || 0);
          regParts.push(`${k} ${Math.min(5, r.days)}d ${v >= 0 ? "+" : "-"}₹${Math.abs(Math.round(v)).toLocaleString("en-IN")} Cr`);
        }
      });
      if (regParts.length) {
        el.regimeStrip.innerHTML = regParts.map((t) => `<span class="ticker-item">${escapeHtml(t)}</span>`).join("");
        el.regimeStrip.hidden = false;
      } else {
        el.regimeStrip.hidden = true;
      }
    }
  }

  /* ---------------- Markdown Renderers ---------------- */
  function renderBlocks(lines) {
    const out = [];
    for (let i = 0; i < lines.length; ) {
      const l = lines[i].trim();
      if (!l || isHr(l)) {
        i += 1;
        continue;
      }
      if (/^>\s?/.test(l)) {
        const q = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          q.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        out.push(`<blockquote class="brief-callout">${renderInline(q.join(" "))}</blockquote>`);
        continue;
      }
      if (/^\d+\.\s+/.test(l)) {
        const li = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          li.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ol>${li.join("")}</ol>`);
        continue;
      }
      if (/^[-*]\s+/.test(l)) {
        const li = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          li.push(`<li>${renderInline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ul>${li.join("")}</ul>`);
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

  function renderGlance(title, lines, id) {
    const tbl = extractTable(lines);
    if (!tbl) {
      return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2><div class="brief-prose">${renderBlocks(lines)}</div></section>`;
    }
    const heads = tbl.headers.map((h) => `<div>${escapeHtml(h)}</div>`).join("");
    const rows = tbl.rows
      .map((c) => {
        const [pillar = "", dev = "", metric = "", note = ""] = c;
        return `<div class="ledger-row"><div class="ledger-pillar">${escapeHtml(stripBold(pillar))}</div><div class="ledger-dev">${renderInline(dev)}</div><div class="ledger-metric">${renderInline(metric)}</div><div class="ledger-note">${renderInline(note)}</div></div>`;
      })
      .join("");
    return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2><div class="ledger-row ledger-head" aria-hidden="true">${heads}</div>${rows}</section>`;
  }

  function renderSpotlight(title, lines, id) {
    const subs = [];
    let cur = { heading: "", lines: [] };
    for (const raw of lines) {
      if (isHr(raw.trim())) continue;
      const m = raw.trim().match(/^###\s+(.+)$/);
      if (m) {
        if (cur.heading || cur.lines.some((x) => x.trim())) subs.push(cur);
        cur = { heading: m[1].trim(), lines: [] };
      } else {
        cur.lines.push(raw);
      }
    }
    if (cur.heading || cur.lines.some((x) => x.trim())) subs.push(cur);

    // Strip any legacy "CA Playbook" section from older issues for a non-practicing reader
    const analyticalSubs = subs.filter((s) => s.heading && !/playbook/i.test(s.heading));
    const displayTitle = title.replace(/^Deep-Dive Spotlight:\s*/i, "").trim();

    const blocks = analyticalSubs
      .map((s) => {
        const isLead = /what happened|key numbers/i.test(s.heading);
        return `<div class="spot-sub ${isLead ? "spot-lead" : ""}"><h3>${escapeHtml(s.heading)}</h3>${renderBlocks(s.lines.map((l) => tidyCitations(l, false)))}</div>`;
      })
      .join("");

    return `<section id="${id}" class="brief-section section-spotlight" tabindex="-1"><span class="spot-label">Spotlight</span><h2 class="section-heading">${escapeHtml(keepAcronyms(displayTitle))}</h2><div class="spot-grid">${blocks}</div></section>`;
  }

  function renderPillar(title, lines, id) {
    const items = [];
    let cur = null;
    const hasH3 = lines.some((l) => /^###\s+/.test(l.trim()));

    for (const raw of lines) {
      if (isHr(raw.trim())) continue;
      if (hasH3) {
        const h3 = raw.trim().match(/^###\s+(.+)$/);
        const b = raw.match(/^\s*[-*]\s+(.+)$/);
        if (h3) {
          if (cur) items.push(cur);
          cur = { header: h3[1].trim(), bullets: [] };
        } else if (b && cur) {
          cur.bullets.push(b[1].trim());
        } else if (cur && raw.trim() && cur.bullets.length) {
          cur.bullets[cur.bullets.length - 1] += " " + raw.trim();
        }
        continue;
      }
      const top = raw.match(/^[-*]\s+(.+)$/);
      const nest = raw.match(/^\s{2,}[-*]\s+(.+)$/);
      if (nest && cur) {
        cur.bullets.push(nest[1].trim());
      } else if (top) {
        if (cur) items.push(cur);
        cur = { header: top[1].trim(), bullets: [], done: /\*\*:?\s*$/.test(top[1].trim()) };
      } else if (cur && raw.trim() && !cur.bullets.length && !cur.done) {
        const piece = raw.trim();
        const glue = /\d$/.test(cur.header) && /^\d/.test(piece) ? "" : " ";
        cur.header += glue + piece;
        if (/\*\*:?\s*$/.test(piece)) cur.done = true;
      }
    }
    if (cur) items.push(cur);

    const cards = items
      .map((item) => {
        const { title: hTitle, ref } = parseItemHeading(item.header);
        const headUrls = bodyUrls(ref);
        const onlyHeadSource = headUrls.length > 0 && bodyUrls(item.bullets.join(" ")).every((u) => headUrls.includes(u));
        // Hide "CA Actionable" boilerplate on older archived issues cleanly
        const facets = item.bullets
          .map((b) => {
            const m = b.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
            if (m) {
              const label = m[1].replace(/:$/, "").trim();
              if (/actionable|playbook/i.test(label)) return "";
              return `<p class="entry-facet"><span class="facet-label">${escapeHtml(label)}:</span> ${renderInline(tidyCitations(m[2].trim(), onlyHeadSource))}</p>`;
            }
            return `<p class="entry-facet">${renderInline(tidyCitations(b, onlyHeadSource))}</p>`;
          })
          .filter(Boolean)
          .join("");

        const hKey = String(hTitle || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
        const priors = (activeIssue && activeIssue.threads && activeIssue.threads[hKey]) || [];
        const priorHtml = priors.length
          ? `<span class="entry-prior">Prior: ${priors
              .map((p) => {
                const label = formatShortDate(p).replace(/^\w+, | \d{4}$/g, "");
                return `<a href="?date=${escapeHtml(p.date_key)}" data-jump-date="${escapeHtml(p.date_key)}">${escapeHtml(label)}</a>`;
              })
              .join(" · ")}</span>`
          : "";

        return `<article class="entry"><h3 class="entry-title">${escapeHtml(keepAcronyms(hTitle))}</h3><div class="entry-ref">${renderInline(ref || "")}${priorHtml}</div><div class="entry-facets">${facets}</div></article>`;
      })
      .join("");

    return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2>${cards || `<div class="brief-prose section-quiet">${renderBlocks(lines)}</div>`}</section>`;
  }

  function renderRadar(title, lines, id) {
    const items = [];
    for (const raw of lines) {
      const m = raw.trim().match(/^[-*]\s+(.+)$/);
      if (!m) continue;
      const line = m[1].trim();
      const cm = line.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
      items.push(
        cm
          ? `<div class="radar-row"><span class="radar-cat">${escapeHtml(stripBold(cm[1]).replace(/:$/, ""))}:</span> ${renderInline(cm[2].trim())}</div>`
          : `<div class="radar-row">${renderInline(line)}</div>`
      );
    }
    return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2><div class="radar-list">${items.join("")}</div></section>`;
  }

  function renderCalendar(title, lines, id) {
    const tbl = extractTable(lines);
    if (!tbl) {
      return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2><div class="brief-prose">${renderBlocks(lines)}</div></section>`;
    }
    const rows = tbl.rows
      .map((c) => {
        const [dt = "", org = "", ev = "", why = ""] = c;
        return `<div class="cal-row"><div class="cal-date">${escapeHtml(stripBold(dt))}</div><div class="cal-org">${escapeHtml(stripBold(org))}</div><div><div class="cal-event">${renderInline(ev)}</div>${why ? `<div class="cal-why">${renderInline(why)}</div>` : ""}</div></div>`;
      })
      .join("");
    return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2><div class="cal-row cal-head" aria-hidden="true"><div>Date</div><div>Body</div><div>Event</div></div>${rows}</section>`;
  }

  function stripFencedBlocks(rawLines) {
    const out = [];
    let inFence = false;
    for (const line of rawLines) {
      if (/^\s*```/.test(line)) {
        inFence = !inFence;
        continue;
      }
      if (!inFence) out.push(line);
    }
    return out;
  }

  function renderBrief(markdown) {
    const lines = stripFencedBlocks(String(markdown || "").replace(/\r\n/g, "\n").split("\n"));
    const sections = [];
    let cur = null;
    for (const line of lines) {
      const h2 = line.match(/^##\s+(.+)$/);
      if (h2) {
        if (cur) sections.push(cur);
        cur = { title: h2[1].trim(), lines: [] };
      } else if (cur) {
        cur.lines.push(line);
      } else if (line.startsWith(">")) {
        cur = { title: "", lines: [line], leadNote: true };
      } else if (line.trim() && !line.startsWith("# ") && !isHr(line.trim())) {
        cur = { title: "Overview", lines: [line] };
      }
    }
    if (cur) sections.push(cur);

    const nav = [];
    const html = sections.map((sec, idx) => {
      const id = `s-${idx + 1}-${slugify(sec.title) || "sec"}`;
      if (sec.leadNote) return renderBlocks(sec.lines);
      nav.push({ id, label: shortNavLabel(sec.title) });
      if (/^at a glance/i.test(sec.title)) return renderGlance(sec.title, sec.lines, id);
      if (/^deep-dive spotlight/i.test(sec.title)) return renderSpotlight(sec.title, sec.lines, id);
      if (/^[1-7]\.\s+/.test(sec.title)) return renderPillar(sec.title, sec.lines, id);
      if (/^quick hits/i.test(sec.title)) return renderRadar(sec.title, sec.lines, id);
      if (/calendar/i.test(sec.title)) return renderCalendar(sec.title, sec.lines, id);
      return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(sec.title)}</h2><div class="brief-prose">${renderBlocks(sec.lines)}</div></section>`;
    });

    el.article.innerHTML = html.join("");
    buildNav(nav);
  }

  function buildNav(items) {
    el.pillarNav.innerHTML = items
      .map((n, i) => `<a href="#${n.id}"${i === 0 ? ' aria-current="true"' : ""}>${escapeHtml(n.label)}</a>`)
      .join("");
    if (observer) {
      observer.disconnect();
      observer = null;
    }
    if (scrollEndHandler) {
      document.removeEventListener("scrollend", scrollEndHandler);
      scrollEndHandler = null;
    }
    const links = Array.from(el.pillarNav.querySelectorAll("a"));
    const secs = items.map((n) => document.getElementById(n.id)).filter(Boolean);

    if (window.CSS && CSS.supports("scroll-target-group", "auto")) {
      scrollEndHandler = () => {
        const cur = el.pillarNav.querySelector("a:target-current");
        if (!cur) return;
        links.forEach((l) => l.setAttribute("aria-current", l === cur ? "true" : "false"));
        if (mobileMQ.matches && cur.scrollIntoView) cur.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
      };
      scrollEndHandler();
      document.addEventListener("scrollend", scrollEndHandler, { passive: true });
      return;
    }

    if (links[0]) links[0].classList.add("target-current");
    observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (!en.isIntersecting) return;
          const href = `#${en.target.id}`;
          links.forEach((l) => {
            const on = l.getAttribute("href") === href;
            l.classList.toggle("target-current", on);
            l.setAttribute("aria-current", on ? "true" : "false");
            if (on && mobileMQ.matches && l.scrollIntoView) l.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
          });
        });
      },
      { rootMargin: "-15% 0px -70% 0px", threshold: 0 }
    );
    secs.forEach((s) => observer.observe(s));
  }

  function initScrollFades() {
    if (window.CSS && CSS.supports("animation-timeline", "scroll()")) return;
    [el.tickerRow, el.pillarNav].forEach((scroller) => {
      if (!scroller) return;
      const update = () => {
        const maxScroll = scroller.scrollWidth - scroller.clientWidth;
        if (maxScroll <= 2) {
          scroller.classList.remove("more-start", "more-end");
          return;
        }
        scroller.classList.toggle("more-start", scroller.scrollLeft > 2);
        scroller.classList.toggle("more-end", scroller.scrollLeft < maxScroll - 2);
      };
      scroller.addEventListener("scroll", update, { passive: true });
      window.addEventListener("resize", update, { passive: true });
      update();
    });
  }

  /* ---------------- Search ---------------- */
  function clearMarks(root) {
    root.querySelectorAll("mark.search-hit").forEach((m) => {
      const p = m.parentNode;
      if (!p) return;
      p.replaceChild(document.createTextNode(m.textContent || ""), m);
      p.normalize();
    });
  }
  function highlight(root, q) {
    let n = 0;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        const parent = node.parentElement;
        if (!parent) return NodeFilter.FILTER_REJECT;
        const tag = parent.tagName || "";
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "MARK") return NodeFilter.FILTER_REJECT;
        if (parent.closest(".is-filtered-out, .section-is-hidden")) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    const nodes = [];
    let cur;
    while ((cur = w.nextNode())) nodes.push(cur);
    nodes.forEach((node) => {
      const txt = node.nodeValue;
      const low = txt.toLowerCase();
      let idx = low.indexOf(q);
      if (idx === -1) return;
      const frag = document.createDocumentFragment();
      let c = 0;
      while (idx !== -1) {
        if (idx > c) frag.appendChild(document.createTextNode(txt.slice(c, idx)));
        const mk = document.createElement("mark");
        mk.className = "search-hit";
        mk.textContent = txt.slice(idx, idx + q.length);
        frag.appendChild(mk);
        n += 1;
        c = idx + q.length;
        idx = low.indexOf(q, c);
      }
      if (c < txt.length) frag.appendChild(document.createTextNode(txt.slice(c)));
      node.parentNode.replaceChild(frag, node);
    });
    return n;
  }

  function applySearch() {
    const q = el.searchInput.value.trim().toLowerCase();
    clearMarks(el.article);
    const secs = el.article.querySelectorAll(".brief-section");
    const rowSel = ".entry, .ledger-row:not(.ledger-head), .radar-row, .cal-row:not(.cal-head)";
    const rows = el.article.querySelectorAll(rowSel);
    if (!q) {
      secs.forEach((s) => s.classList.remove("section-is-hidden"));
      rows.forEach((r) => r.classList.remove("is-filtered-out"));
      el.searchCount.textContent = "";
      return;
    }
    secs.forEach((sec) => {
      const sr = Array.from(sec.querySelectorAll(rowSel));
      if (sr.length) {
        let vis = 0;
        sr.forEach((r) => {
          const hit = r.textContent.toLowerCase().includes(q);
          r.classList.toggle("is-filtered-out", !hit);
          if (hit) vis += 1;
        });
        sec.classList.toggle("section-is-hidden", vis === 0);
      } else {
        sec.classList.toggle("section-is-hidden", !sec.textContent.toLowerCase().includes(q));
      }
    });
    const hits = highlight(el.article, q);
    el.searchCount.textContent = `${hits} match${hits === 1 ? "" : "es"}`;
  }

  function openSearch() {
    el.searchBar.hidden = false;
    el.searchToggle.setAttribute("aria-expanded", "true");
    el.searchInput.focus();
    syncOffsets();
  }
  function closeSearch() {
    el.searchInput.value = "";
    el.searchBar.hidden = true;
    el.searchToggle.setAttribute("aria-expanded", "false");
    applySearch();
    syncOffsets();
  }

  el.searchToggle.addEventListener("click", () => (el.searchBar.hidden ? openSearch() : closeSearch()));
  el.searchClear.addEventListener("click", closeSearch);
  let st = null;
  el.searchInput.addEventListener("input", () => {
    clearTimeout(st);
    st = setTimeout(applySearch, 70);
  });
  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "");
    if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || (!typing && e.key === "/")) {
      e.preventDefault();
      openSearch();
    } else if (e.key === "Escape" && !el.searchBar.hidden) {
      closeSearch();
    }
  });

  el.printBtn.addEventListener("click", () => {
    const open = el.sourcesDrawer.open;
    if (!el.sourcesDrawer.hidden) el.sourcesDrawer.open = true;
    window.print();
    if (!open) window.addEventListener("afterprint", () => (el.sourcesDrawer.open = false), { once: true });
  });

  /* ---------------- Sources & Issue ---------------- */
  function formatSourceItem(s) {
    let dom = "";
    try {
      dom = new URL(s.url).hostname.replace(/^www\./, "");
    } catch {}
    const pub = String(s.publisher || "").trim();
    const metaLabel = pub && pub.toLowerCase() !== "news.google.com" ? pub : dom;
    const title = s.title || metaLabel || dom;
    return `<li><a href="${escapeHtml(sanitizeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a>${metaLabel ? `<span class="source-domain">(${escapeHtml(metaLabel)})</span>` : ""}</li>`;
  }

  function renderSources(sources) {
    const valid = Array.isArray(sources) ? sources.filter((s) => s?.url && /^https?:\/\//i.test(s.url)) : [];
    if (!valid.length) {
      el.sourcesDrawer.hidden = true;
      return;
    }
    el.sourcesCount.textContent = String(valid.length);
    const hasGroups = valid.some((s) => s.group);
    if (!hasGroups) {
      el.sourcesList.innerHTML = `<ol class="sources-list">${valid.map(formatSourceItem).join("")}</ol>`;
      el.sourcesDrawer.hidden = false;
      return;
    }
    const buckets = [
      { key: "cited", label: "Cited in This Edition", items: valid.filter((s) => s.group === "cited") },
      { key: "official", label: "Official Releases", items: valid.filter((s) => s.group === "official") },
      { key: "other", label: "Other Headlines", items: valid.filter((s) => s.group !== "cited" && s.group !== "official") },
    ].filter((b) => b.items.length > 0);
    el.sourcesList.innerHTML = buckets
      .map(
        (b) =>
          `<div class="sources-group"><h3 class="sources-group-title">${escapeHtml(b.label)} (${b.items.length})</h3><ol class="sources-list">${b.items.map(formatSourceItem).join("")}</ol></div>`
      )
      .join("");
    el.sourcesDrawer.hidden = false;
  }

  function renderChecks(issue) {
    const v = issue?.meta?.verification || {};
    const conflicts = Array.isArray(v.conflicts) ? v.conflicts : [];
    el.editionNote.hidden = !conflicts.length;
    el.editionNote.textContent = conflicts.length ? `Check: ${conflicts.join(" ")}` : "";

    const flags = Array.isArray(v.flags)
      ? v.flags
      : (v.unverified_body_claims || []).map((figure) => ({ figure, issue: "not found as written in the source text; it may be a calculation" }));
    el.checksDrawer.hidden = !flags.length;
    el.checksCount.textContent = String(flags.length);
    el.checksList.innerHTML = flags
      .map((f) => `<li><strong>${escapeHtml(f.figure)}</strong>${f.section ? ` in ${escapeHtml(f.section)}` : ""}: ${escapeHtml(f.issue)}</li>`)
      .join("");
  }

  function formatFooterMeta(issue) {
    const meta = issue?.meta;
    if (meta && typeof meta === "object") {
      const parts = [];
      if (Number.isFinite(Number(meta.feeds_ok)) && Number.isFinite(Number(meta.feeds_total))) {
        parts.push(`${meta.feeds_ok}/${meta.feeds_total} feeds`);
      }
      const cited = Number(meta.inline_citations ?? issue.inline_citations);
      if (Number.isFinite(cited) && cited > 0) {
        parts.push(`${cited} cited link${cited === 1 ? "" : "s"}`);
      }
      if (meta.verification?.checked) {
        parts.push(`${meta.verification.traced} of ${meta.verification.checked} figures matched to their source`);
      }
      const modelShort = String(meta.model || issue.model || "").replace(/\s*\([^)]*\)/g, "").trim();
      if (modelShort) parts.push(`Written by ${modelShort}`);
      const missed = (meta.writer_failures || []).find((f) => f.writer === "claude");
      if (missed) parts.push(`Claude unavailable: ${missed.reason}`);
      if (parts.length) return parts.join(" · ");
    }
    return `${issue.model || "Automated"} · ${issue.date_key || ""}`;
  }

  function renderIssue(issue) {
    activeIssue = issue;
    if (!issue) {
      el.article.innerHTML = '<p class="empty-state">No editions found yet.</p>';
      el.sourcesDrawer.hidden = true;
      return;
    }
    const words = Number(issue.word_count) || String(issue.markdown || "").trim().split(/\s+/).length;
    const mins = Math.max(1, Math.round(words / 225));
    el.metaDate.textContent = issue.date_label || issue.date_key || "Latest";
    el.metaReadtime.textContent = `${mins} min read`;
    el.metaWords.textContent = `${words.toLocaleString("en-IN")} words`;
    el.metaUpdated.textContent = issue.generated_at ? `Updated ${issue.generated_at}` : "";
    el.sampleBadge.hidden = !issue.is_sample;
    el.footerModel.textContent = formatFooterMeta(issue);

    renderTicker(issue);
    renderBrief(issue.markdown);
    renderChecks(issue);
    renderSources(issue.sources);
    applySearch();
    syncOffsets();
    initScrollFades();
  }

  function updateArchiveButtons(selected) {
    const idx = indexEntries.findIndex((x) => x.date_key === selected);
    if (el.archivePrev) el.archivePrev.disabled = idx === -1 || idx >= indexEntries.length - 1;
    if (el.archiveNext) el.archiveNext.disabled = idx <= 0;
  }

  function populateArchive(selected) {
    el.archiveSelect.innerHTML = "";
    const list = indexEntries;
    if (!list.length) {
      const opt = document.createElement("option");
      opt.textContent = "No editions";
      el.archiveSelect.appendChild(opt);
      el.archiveSelect.disabled = true;
      updateArchiveButtons("");
      return;
    }
    el.archiveSelect.disabled = false;
    list.forEach((entry) => {
      const opt = document.createElement("option");
      opt.value = entry.date_key;
      opt.textContent = formatShortDate(entry) + (entry.is_sample ? " (Sample)" : "");
      if (opt.value === selected) opt.selected = true;
      el.archiveSelect.appendChild(opt);
    });
    updateArchiveButtons(el.archiveSelect.value);
  }

  function loadIssueByDate(dateKey, updateUrl) {
    if (!dateKey) return;
    if (el.archiveSelect.value !== dateKey) el.archiveSelect.value = dateKey;
    updateArchiveButtons(dateKey);
    if (issueCache.has(dateKey)) {
      renderIssue(issueCache.get(dateKey));
      if (updateUrl && /^https?:$/.test(window.location.protocol)) {
        const u = new URL(window.location.href);
        u.searchParams.set("date", dateKey);
        history.replaceState(null, "", u.toString());
      }
      window.scrollTo({ top: 0, behavior: "auto" });
      return;
    }
    if (!/^https?:$/.test(window.location.protocol)) {
      el.article.innerHTML = `<p class="empty-state">Offline mode only includes the latest edition (${escapeHtml(window.CA_BRIEF_LATEST?.date_key || "")}). Open the hosted URL to browse older dates.</p>`;
      return;
    }
    el.article.innerHTML = `<p class="loading-state">Loading ${escapeHtml(dateKey)} edition…</p>`;
    fetch(`data/issues/${encodeURIComponent(dateKey)}.json`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data || !data.date_key) {
          el.article.innerHTML = `<p class="empty-state">Could not load edition for ${escapeHtml(dateKey)}.</p>`;
          return;
        }
        issueCache.set(data.date_key, data);
        renderIssue(data);
        if (updateUrl) {
          const u = new URL(window.location.href);
          u.searchParams.set("date", data.date_key);
          history.replaceState(null, "", u.toString());
        }
        window.scrollTo({ top: 0, behavior: "auto" });
      })
      .catch(() => {
        el.article.innerHTML = `<p class="empty-state">Failed to fetch edition for ${escapeHtml(dateKey)}.</p>`;
      });
  }

  el.archiveSelect.addEventListener("change", () => {
    loadIssueByDate(el.archiveSelect.value, true);
  });
  if (el.archivePrev) {
    el.archivePrev.addEventListener("click", () => {
      const idx = indexEntries.findIndex((x) => x.date_key === el.archiveSelect.value);
      if (idx !== -1 && idx + 1 < indexEntries.length) {
        loadIssueByDate(indexEntries[idx + 1].date_key, true);
      }
    });
  }
  if (el.archiveNext) {
    el.archiveNext.addEventListener("click", () => {
      const idx = indexEntries.findIndex((x) => x.date_key === el.archiveSelect.value);
      if (idx > 0) {
        loadIssueByDate(indexEntries[idx - 1].date_key, true);
      }
    });
  }

  function renderFallbackLocal(requestedDate) {
    const latest = window.CA_BRIEF_LATEST || null;
    if (latest) {
      populateArchive(requestedDate && indexEntries.some((x) => x.date_key === requestedDate) ? requestedDate : latest.date_key);
      renderIssue(latest);
    } else if (indexEntries.length) {
      populateArchive(requestedDate || indexEntries[0].date_key);
    } else {
      renderIssue(null);
    }
  }

  function init() {
    indexEntries.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
    const requestedDate = new URLSearchParams(window.location.search).get("date");

    // On HTTP(S), fetch data/index.json first to prevent a flash of stale latest.js.
    if (/^https?:$/.test(window.location.protocol)) {
      fetch("data/index.json", { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((freshIndex) => {
          if (!Array.isArray(freshIndex) || !freshIndex.length) {
            renderFallbackLocal(requestedDate);
            return;
          }
          freshIndex.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
          indexEntries = freshIndex;

          const targetKey =
            requestedDate && freshIndex.some((x) => x.date_key === requestedDate)
              ? requestedDate
              : freshIndex[0].date_key;
          populateArchive(targetKey);

          const cached = issueCache.get(targetKey);
          const targetMeta = freshIndex.find((x) => x.date_key === targetKey);
          if (cached && (!targetMeta || targetMeta.generated_at === cached.generated_at)) {
            renderIssue(cached);
          } else {
            issueCache.delete(targetKey);
            loadIssueByDate(targetKey, false);
          }
        })
        .catch(() => renderFallbackLocal(requestedDate));
      return;
    }

    renderFallbackLocal(requestedDate);
  }

  el.article.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-jump-date]");
    if (!a) return;
    e.preventDefault();
    loadIssueByDate(a.getAttribute("data-jump-date"), true);
  });

  let libraryCache = null;
  function populateLibraryFilters(data) {
    if (el.libraryFilter) {
      const statutes = new Set();
      data.forEach((x) => {
        const list = Array.isArray(x.statutes) && x.statutes.length ? x.statutes : [x.statute].filter(Boolean);
        list.forEach((s) => statutes.add(s));
      });
      el.libraryFilter.innerHTML =
        `<option value="all">All statutes (${data.length})</option>` +
        Array.from(statutes).sort().map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
    }
    if (el.libraryBodyFilter) {
      const bodies = new Set();
      data.forEach((x) => {
        const list = Array.isArray(x.bodies) && x.bodies.length ? x.bodies : [x.body].filter(Boolean);
        list.forEach((b) => bodies.add(b));
      });
      el.libraryBodyFilter.innerHTML =
        `<option value="all">All bodies</option>` +
        Array.from(bodies).sort().map((b) => `<option value="${escapeHtml(b)}">${escapeHtml(b)}</option>`).join("");
    }
  }
  function renderLibraryRows() {
    if (!el.libraryList || !Array.isArray(libraryCache)) return;
    const statuteF = el.libraryFilter ? el.libraryFilter.value : "all";
    const bodyF = el.libraryBodyFilter ? el.libraryBodyFilter.value : "all";
    const q = el.librarySearch ? el.librarySearch.value.trim().toLowerCase() : "";
    const rows = libraryCache.filter((r) => {
      const sts = Array.isArray(r.statutes) && r.statutes.length ? r.statutes : [r.statute].filter(Boolean);
      const bds = Array.isArray(r.bodies) && r.bodies.length ? r.bodies : [r.body].filter(Boolean);
      if (statuteF !== "all" && !sts.includes(statuteF)) return false;
      if (bodyF !== "all" && !bds.includes(bodyF)) return false;
      if (q) {
        const hay = `${r.title || ""} ${sts.join(" ")} ${bds.join(" ")} ${(r.refs || []).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    el.libraryCount.textContent = String(rows.length);
    el.libraryList.innerHTML = rows
      .map((r) => {
        const sts = Array.isArray(r.statutes) && r.statutes.length ? r.statutes : [r.statute].filter(Boolean);
        const bds = Array.isArray(r.bodies) && r.bodies.length ? r.bodies : [r.body].filter(Boolean);
        const tag = [...bds, ...sts].filter(Boolean).join(" · ");
        const link = r.url
          ? `<a href="${escapeHtml(sanitizeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${escapeHtml(r.title)}</a>`
          : escapeHtml(r.title);
        const official =
          r.primary_url && r.primary_url !== r.url
            ? ` <a href="${escapeHtml(sanitizeUrl(r.primary_url))}" target="_blank" rel="noopener noreferrer">[Official]</a>`
            : "";
        const refs =
          Array.isArray(r.refs) && r.refs.length
            ? `<span class="lib-refs">${escapeHtml(r.refs.slice(0, 4).join(" · "))}</span>`
            : "";
        return `<li>${link}${official} <span class="source-domain">(${escapeHtml(r.date_key)}${tag ? ` · ${escapeHtml(tag)}` : ""})</span>${refs}</li>`;
      })
      .join("");
  }
  if (el.libraryDrawer) {
    const hasOfflineLib = Array.isArray(window.CA_BRIEF_LIBRARY) && window.CA_BRIEF_LIBRARY.length > 0;
    const isHttp = /^https?:$/.test(window.location.protocol);
    if (isHttp || hasOfflineLib) {
      el.libraryDrawer.hidden = false;
      if (hasOfflineLib && !isHttp) {
        libraryCache = window.CA_BRIEF_LIBRARY;
        el.libraryCount.textContent = String(libraryCache.length);
      }
      el.libraryDrawer.addEventListener("toggle", () => {
        if (!el.libraryDrawer.open) return;
        if (libraryCache) {
          populateLibraryFilters(libraryCache);
          renderLibraryRows();
          return;
        }
        el.libraryCount.textContent = "Loading…";
        fetch("data/library.json", { cache: "no-store" })
          .then((r) => (r.ok ? r.json() : []))
          .then((data) => {
            libraryCache = Array.isArray(data) ? data : [];
            populateLibraryFilters(libraryCache);
            renderLibraryRows();
          })
          .catch(() => {
            libraryCache = [];
            el.libraryCount.textContent = "0";
          });
      });
      if (el.libraryFilter) el.libraryFilter.addEventListener("change", renderLibraryRows);
      if (el.libraryBodyFilter) el.libraryBodyFilter.addEventListener("change", renderLibraryRows);
      if (el.librarySearch) el.librarySearch.addEventListener("input", renderLibraryRows);
    }
  }

  init();
})();
