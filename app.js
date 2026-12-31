(function () {
  "use strict";

  const el = {
    siteHeader: document.getElementById("site-header"),
    navWrap: document.getElementById("pillar-nav-wrap"),
    progress: document.getElementById("reading-progress"),
    archiveSelect: document.getElementById("archive-select"),
    searchToggle: document.getElementById("search-toggle"),
    searchBar: document.getElementById("search-bar"),
    searchInput: document.getElementById("search-input"),
    searchCount: document.getElementById("search-count"),
    searchClear: document.getElementById("search-clear"),
    themeToggle: document.getElementById("theme-toggle"),
    printBtn: document.getElementById("print-btn"),
    tickerWrap: document.getElementById("ticker-wrap"),
    tickerRow: document.getElementById("ticker-row"),
    pillarNav: document.getElementById("pillar-nav"),
    metaDate: document.getElementById("meta-date"),
    metaReadtime: document.getElementById("meta-readtime"),
    metaWords: document.getElementById("meta-words"),
    metaUpdated: document.getElementById("meta-updated"),
    sampleBadge: document.getElementById("sample-badge"),
    heroSubtitle: document.getElementById("hero-subtitle"),
    article: document.getElementById("issue-article"),
    sourcesDrawer: document.getElementById("sources-drawer"),
    sourcesCount: document.getElementById("sources-count"),
    sourcesList: document.getElementById("sources-list"),
    footerModel: document.getElementById("footer-model"),
  };

  let indexEntries = Array.isArray(window.CA_BRIEF_INDEX) ? [...window.CA_BRIEF_INDEX] : [];
  const issueCache = new Map();
  if (window.CA_BRIEF_LATEST && window.CA_BRIEF_LATEST.date_key) {
    issueCache.set(window.CA_BRIEF_LATEST.date_key, window.CA_BRIEF_LATEST);
  }
  let activeIssue = null;
  let observer = null;

  /* ---------------- Theme ---------------- */
  const colorMeta = document.querySelector('meta[name="color-scheme"]');
  const darkMQ = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredScheme() {
    try {
      const v = localStorage.getItem("color-scheme");
      return v === "light" || v === "dark" ? v : null;
    } catch {
      return null;
    }
  }
  function applyScheme(v) {
    if (colorMeta) colorMeta.content = v === "light" || v === "dark" ? v : "light dark";
  }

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

  function renderInline(raw) {
    const links = [];
    let t = String(raw || "").replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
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

  function parseItemHeading(text) {
    const clean = text.trim().replace(/:$/, "").trim();
    const m = clean.match(/^\*\*(.+?)\*\*(?:\s*\((.+)\))?:?$/);
    if (m) {
      let title = m[1].trim().replace(/:$/, "").trim();
      let ref = (m[2] || "").trim();
      if (!ref) {
        // Match trailing (Date · [Source](url)) without breaking nested markdown links
        const inner = title.match(/^(.*?)\s*\(([^()]+(?:\([^()]*\)[^()]*)*)\)\s*$/);
        if (inner && inner[2].length >= 3) {
          title = inner[1].trim();
          ref = inner[2].trim();
        }
      }
      return { title: cleanBrackets(title), ref: ref.replace(/\s+/g, " ").trim() };
    }
    const plain = clean.replace(/\*\*/g, "").trim();
    const inner = plain.match(/^(.*?)\s*\(([^()]+(?:\([^()]*\)[^()]*)*)\)\s*:?$/);
    return inner && inner[2].length >= 3
      ? { title: cleanBrackets(inner[1]), ref: inner[2].replace(/\s+/g, " ").trim() }
      : { title: cleanBrackets(plain), ref: "" };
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
    if (!pulse.length) {
      el.tickerWrap.hidden = true;
      return;
    }
    el.tickerRow.innerHTML = pulse
      .map((m) => {
        const pct = Number(m.change_pct || 0);
        const sign = pct > 0 ? "+" : "";
        const cls = Math.abs(pct) < 0.01 ? "is-flat" : pct > 0 ? "is-up" : "is-down";
        const val = `${m.prefix || ""}${Number(m.price).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}${m.suffix || ""}`;
        return `<span class="ticker-item"><span class="ticker-name">${escapeHtml(m.label)}</span><span class="ticker-val">${escapeHtml(val)}</span><span class="ticker-chg ${cls}">${sign}${pct.toFixed(2)}%</span></span>`;
      })
      .join("");
    el.tickerWrap.hidden = false;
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
        return `<div class="spot-sub ${isLead ? "spot-lead" : ""}"><h3>${escapeHtml(s.heading)}</h3>${renderBlocks(s.lines)}</div>`;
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
        // Hide "CA Actionable" boilerplate on older archived issues cleanly
        const facets = item.bullets
          .map((b) => {
            const m = b.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
            if (m) {
              const label = m[1].replace(/:$/, "").trim();
              if (/actionable|playbook/i.test(label)) return "";
              return `<p class="entry-facet"><span class="facet-label">${escapeHtml(label)}:</span> ${renderInline(m[2].trim())}</p>`;
            }
            return `<p class="entry-facet">${renderInline(b)}</p>`;
          })
          .filter(Boolean)
          .join("");

        return `<article class="entry"><div class="entry-ref">${renderInline(ref || "")}</div><div class="entry-body"><h3 class="entry-title">${escapeHtml(keepAcronyms(hTitle))}</h3>${facets}</div></article>`;
      })
      .join("");

    return `<section id="${id}" class="brief-section" tabindex="-1"><h2 class="section-heading">${escapeHtml(title)}</h2>${cards}</section>`;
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

  function renderBrief(markdown) {
    const lines = String(markdown || "").replace(/\r\n/g, "\n").split("\n");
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
    if (observer) observer.disconnect();
    const links = Array.from(el.pillarNav.querySelectorAll("a"));
    const secs = items.map((n) => document.getElementById(n.id)).filter(Boolean);

    if (window.CSS && CSS.supports("scroll-target-group", "auto")) {
      const sync = () => {
        const cur = el.pillarNav.querySelector("a:target-current");
        if (!cur) return;
        links.forEach((l) => l.setAttribute("aria-current", l === cur ? "true" : "false"));
        if (mobileMQ.matches && cur.scrollIntoView) cur.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
      };
      sync();
      document.removeEventListener("scrollend", sync);
      document.addEventListener("scrollend", sync, { passive: true });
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
        const tag = node.parentElement?.tagName || "";
        return tag === "SCRIPT" || tag === "STYLE" || tag === "MARK" ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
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
    const entries = el.article.querySelectorAll(".entry");
    if (!q) {
      secs.forEach((s) => s.classList.remove("section-is-hidden"));
      entries.forEach((e) => e.classList.remove("is-filtered-out"));
      el.searchCount.textContent = "";
      return;
    }
    secs.forEach((sec) => {
      const se = Array.from(sec.querySelectorAll(".entry"));
      if (se.length) {
        let vis = 0;
        se.forEach((e) => {
          const hit = e.textContent.toLowerCase().includes(q);
          e.classList.toggle("is-filtered-out", !hit);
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
    el.footerModel.textContent = `${issue.model || "Automated"} · ${issue.date_key || ""}`;

    renderTicker(issue);
    renderBrief(issue.markdown);
    renderSources(issue.sources);
    applySearch();
    syncOffsets();
  }

  function populateArchive(selected) {
    el.archiveSelect.innerHTML = "";
    const list = indexEntries.slice(0, 60);
    if (!list.length) {
      const opt = document.createElement("option");
      opt.textContent = "No editions";
      el.archiveSelect.appendChild(opt);
      el.archiveSelect.disabled = true;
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
  }

  function loadIssueByDate(dateKey, updateUrl) {
    if (!dateKey) return;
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

  function init() {
    indexEntries.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
    const requestedDate = new URLSearchParams(window.location.search).get("date");
    const latest = window.CA_BRIEF_LATEST || null;

    if (latest) {
      populateArchive(requestedDate || latest.date_key);
      renderIssue(latest);
    } else if (indexEntries.length) {
      populateArchive(requestedDate || indexEntries[0].date_key);
    } else {
      renderIssue(null);
    }

    if (/^https?:$/.test(window.location.protocol)) {
      fetch("data/index.json", { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((freshIndex) => {
          if (!Array.isArray(freshIndex) || !freshIndex.length) return;
          freshIndex.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
          indexEntries = freshIndex;

          const targetKey =
            requestedDate && freshIndex.some((x) => x.date_key === requestedDate)
              ? requestedDate
              : freshIndex[0].date_key;
          populateArchive(targetKey);

          const targetMeta = freshIndex.find((x) => x.date_key === targetKey);
          const alreadyFresh =
            activeIssue &&
            activeIssue.date_key === targetKey &&
            (!targetMeta || targetMeta.generated_at === activeIssue.generated_at);

          if (!alreadyFresh) {
            issueCache.delete(targetKey);
            loadIssueByDate(targetKey, false);
          }
        })
        .catch(() => {});
    }
  }

  init();
})();
