(function () {
  "use strict";

  const el = {
    siteHeader: document.getElementById("site-header"),
    pillarNavWrap: document.getElementById("pillar-nav-wrap"),
    progress: document.getElementById("reading-progress"),
    archiveSelect: document.getElementById("archive-select"),
    searchToggle: document.getElementById("search-toggle"),
    searchBox: document.getElementById("search-box"),
    searchInput: document.getElementById("search-input"),
    searchClear: document.getElementById("search-clear"),
    searchStatus: document.getElementById("search-status"),
    themeToggle: document.getElementById("theme-toggle"),
    printBtn: document.getElementById("print-btn"),
    backToTop: document.getElementById("back-to-top"),
    sampleBadge: document.getElementById("sample-badge"),
    metaDate: document.getElementById("meta-date"),
    metaReadtime: document.getElementById("meta-readtime"),
    metaWords: document.getElementById("meta-words"),
    metaUpdated: document.getElementById("meta-updated"),
    heroTitle: document.getElementById("hero-title"),
    heroSubtitle: document.getElementById("hero-subtitle"),
    pillarNav: document.getElementById("pillar-nav"),
    article: document.getElementById("issue-article"),
    sourcesDrawer: document.getElementById("sources-drawer"),
    sourcesCount: document.getElementById("sources-count"),
    sourcesList: document.getElementById("sources-list"),
    footerModel: document.getElementById("footer-model"),
  };

  let issues = Array.isArray(window.CA_BRIEF_ISSUES) ? [...window.CA_BRIEF_ISSUES] : [];
  let activeIssue = null;
  let scrollSpyObserver = null;

  /* ---------------- Theme toggle ---------------- */
  const colorMeta = document.querySelector('meta[name="color-scheme"]');
  const systemDarkMQ = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredScheme() {
    try {
      const value = localStorage.getItem("color-scheme");
      return value === "light" || value === "dark" ? value : null;
    } catch {
      return null;
    }
  }

  function applyScheme(value) {
    if (!colorMeta) return;
    colorMeta.content = value === "light" || value === "dark" ? value : "light dark";
  }

  function getRenderedScheme() {
    return getStoredScheme() || (systemDarkMQ.matches ? "dark" : "light");
  }

  el.themeToggle.addEventListener("click", () => {
    const target = getRenderedScheme() === "dark" ? "light" : "dark";
    const systemPref = systemDarkMQ.matches ? "dark" : "light";
    try {
      if (target === systemPref) {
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

  window.addEventListener("storage", (event) => {
    if (event.key === "color-scheme") applyScheme(event.newValue);
  });

  /* ---------------- Reading progress fallback ---------------- */
  if (!window.CSS || !CSS.supports("animation-timeline", "scroll()")) {
    const updateProgress = () => {
      const scrollable = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const ratio = Math.min(1, Math.max(0, window.scrollY / scrollable));
      el.progress.style.transform = `scaleX(${ratio})`;
    };
    window.addEventListener("scroll", updateProgress, { passive: true });
    window.addEventListener("resize", updateProgress, { passive: true });
    updateProgress();
  }

  /* ---------------- Sticky offset sync + mobile search + back-to-top ---------------- */
  const mobileMQ = window.matchMedia("(max-width: 720px)");

  function syncStickyOffsets() {
    const headerH = mobileMQ.matches ? 0 : (el.siteHeader?.offsetHeight || 0);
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
  syncStickyOffsets();

  if (el.searchToggle && el.searchBox) {
    el.searchToggle.addEventListener("click", () => {
      const opening = !el.searchBox.classList.contains("is-open");
      el.searchBox.classList.toggle("is-open", opening);
      el.searchToggle.setAttribute("aria-expanded", String(opening));
      if (opening) el.searchInput.focus();
      syncStickyOffsets();
    });
  }

  if (el.backToTop) {
    const toggleBackToTop = () => {
      el.backToTop.hidden = window.scrollY < 450;
    };
    window.addEventListener("scroll", toggleBackToTop, { passive: true });
    toggleBackToTop();
    el.backToTop.addEventListener("click", () => {
      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
    });
  }

  /* ---------------- Safe HTML / Markdown parsing ---------------- */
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

  function renderInline(raw) {
    const placeholders = [];
    let text = String(raw || "").replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
      const safe = sanitizeUrl(url);
      const token = `\u0000LINK${placeholders.length}\u0000`;
      const attrs = safe === "#" ? "" : ' target="_blank" rel="noopener noreferrer"';
      placeholders.push(`<a href="${escapeHtml(safe)}"${attrs}>${escapeHtml(label)}</a>`);
      return token;
    });

    text = escapeHtml(text);
    text = text.replace(/`([^`]+)`/g, "<code>$1</code>");
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, "<em>$1</em>");
    return text.replace(/\u0000LINK(\d+)\u0000/g, (_, idx) => placeholders[Number(idx)] || "");
  }

  function slugify(value) {
    return String(value)
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48);
  }

  function shortNavLabel(heading) {
    if (/^at a glance/i.test(heading)) return "At a glance";
    if (/^deep-dive spotlight/i.test(heading)) return "Spotlight";
    if (/^1\.\s*macro/i.test(heading)) return "Macro";
    if (/^2\.\s*micro/i.test(heading)) return "Markets";
    if (/^3\.\s*ca regulatory/i.test(heading)) return "Tax & reg";
    if (/^4\.\s*accounting/i.test(heading)) return "Standards";
    if (/^5\.\s*real estate/i.test(heading)) return "Real estate";
    if (/^7-day compliance/i.test(heading)) return "Calendar";
    return heading.length > 20 ? heading.slice(0, 18).trim() + "…" : heading;
  }

  function isHr(line) {
    return /^(-{3,}|\*{3,}|_{3,})$/.test(line.trim());
  }

  function isTableSeparator(line) {
    return /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(line.trim());
  }

  function splitTableRow(line) {
    let trimmed = line.trim();
    if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
    if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
    return trimmed.split("|").map((cell) => cell.trim());
  }

  function stripBold(text) {
    return String(text || "").replace(/\*\*/g, "").trim();
  }

  /* Bespoke renderers for At a Glance ledger and 7-Day Compliance Timeline */
  function renderGlanceLedger(headerCells, rows) {
    const heads = headerCells.map((h) => `<div>${escapeHtml(h)}</div>`).join("");
    const body = rows
      .map((cells) => {
        const [pillar = "", dev = "", metric = "", impact = ""] = cells;
        return `
          <div class="glance-row">
            <div class="glance-pillar">${escapeHtml(stripBold(pillar))}</div>
            <div class="glance-dev">${renderInline(dev)}</div>
            <div class="glance-metric"><span class="glance-metric-chip">${renderInline(metric)}</span></div>
            <div class="glance-impact">${renderInline(impact)}</div>
          </div>
        `;
      })
      .join("");
    return `<div class="glance-list"><div class="glance-row glance-head" aria-hidden="true">${heads}</div>${body}</div>`;
  }

  function renderComplianceTimeline(rows) {
    const items = rows
      .map((cells) => {
        const [date = "", org = "", event = "", why = ""] = cells;
        return `
          <li class="timeline-item">
            <div class="timeline-date">${escapeHtml(stripBold(date))}</div>
            <div class="timeline-rail" aria-hidden="true"><span class="timeline-dot"></span></div>
            <div class="timeline-body">
              <div class="timeline-org">${escapeHtml(stripBold(org))}</div>
              <div class="timeline-event">${renderInline(event)}</div>
              ${why ? `<div class="timeline-why">${renderInline(why)}</div>` : ""}
            </div>
          </li>
        `;
      })
      .join("");
    return `<ol class="timeline">${items}</ol>`;
  }

  function renderGenericTable(headerCells, rows) {
    const thead = headerCells.map((h) => `<th scope="col">${renderInline(h)}</th>`).join("");
    const tbody = rows
      .map((cells) => {
        const padded = headerCells.map((_, i) => cells[i] ?? "");
        return (
          "<tr>" +
          padded
            .map((cell, i) =>
              i === 0 ? `<th scope="row">${renderInline(cell)}</th>` : `<td>${renderInline(cell)}</td>`
            )
            .join("") +
          "</tr>"
        );
      })
      .join("");
    return `<div tabindex="0" role="region" class="table-wrapper"><table class="brief-table"><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`;
  }

  function renderMarkdownBlocks(lines, sectionKind) {
    const out = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i].trim();
      if (!line || isHr(line)) {
        i += 1;
        continue;
      }

      // Markdown table
      if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        const headers = splitTableRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim().includes("|")) {
          rows.push(splitTableRow(lines[i]));
          i += 1;
        }
        if (sectionKind === "glance" && headers.length >= 4) {
          out.push(renderGlanceLedger(headers, rows));
        } else if (sectionKind === "calendar" && headers.length >= 3) {
          out.push(renderComplianceTimeline(rows));
        } else {
          out.push(renderGenericTable(headers, rows));
        }
        continue;
      }

      // Blockquote callout
      if (/^>\s?/.test(line)) {
        const quoteLines = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        out.push(`<blockquote class="brief-callout">${renderInline(quoteLines.join(" "))}</blockquote>`);
        continue;
      }

      // Ordered list
      if (/^\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          items.push(`<li>${renderInline(lines[i].trim().replace(/^\d+\.\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ol>${items.join("")}</ol>`);
        continue;
      }

      // Unordered list
      if (/^[-*]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          items.push(`<li>${renderInline(lines[i].trim().replace(/^[-*]\s+/, ""))}</li>`);
          i += 1;
        }
        out.push(`<ul>${items.join("")}</ul>`);
        continue;
      }

      // Paragraph
      const paraLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !isHr(lines[i].trim()) &&
        !/^[-*]\s+/.test(lines[i].trim()) &&
        !/^\d+\.\s+/.test(lines[i].trim()) &&
        !/^>\s?/.test(lines[i].trim()) &&
        !/^###\s+/.test(lines[i].trim()) &&
        !(lines[i].trim().includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
      ) {
        paraLines.push(lines[i].trim());
        i += 1;
      }
      if (paraLines.length) {
        out.push(`<p>${renderInline(paraLines.join(" "))}</p>`);
      }
    }

    return out.join("");
  }

  function renderSpotlightSection(sectionTitle, bodyLines, sectionId) {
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
    const cardsHtml = subs
      .filter((s) => s.heading)
      .map((s) => {
        const isPlaybook = /playbook/i.test(s.heading);
        const isLead = /what happened|key numbers/i.test(s.heading);
        const cls = isPlaybook
          ? "spotlight-sub spotlight-sub-playbook"
          : isLead
            ? "spotlight-sub spotlight-sub-lead"
            : "spotlight-sub";
        return `
          <div class="${cls}">
            <h3>${escapeHtml(s.heading)}</h3>
            ${renderMarkdownBlocks(s.lines, "spotlight")}
          </div>
        `;
      })
      .join("");

    const leadLines = subs.filter((s) => !s.heading).flatMap((s) => s.lines);
    const leadHtml = leadLines.some((l) => l.trim())
      ? `<div class="brief-prose">${renderMarkdownBlocks(leadLines, "spotlight")}</div>`
      : "";

    return `
      <section id="${sectionId}" class="brief-section section-spotlight" tabindex="-1">
        <h2 class="section-heading">
          <span class="spotlight-kicker">Deep-Dive Spotlight</span>
          ${escapeHtml(displayTitle || sectionTitle)}
        </h2>
        ${leadHtml}
        <div class="spotlight-grid">${cardsHtml}</div>
      </section>
    `;
  }

  function cleanHeadlineBrackets(text) {
    return String(text || "")
      .replace(/^\[+|\]+$/g, "")
      .replace(/\s+/g, " ")
      .trim();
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
      return { title: cleanHeadlineBrackets(title), ref: cleanHeadlineBrackets(ref) };
    }
    // Fallback if markdown omitted/split closing asterisks
    const fallback = clean.replace(/\*\*/g, "").trim();
    const inner = fallback.match(/^(.*?)\s*\(([^()]{3,})\)\s*:?$/);
    if (inner) {
      return { title: cleanHeadlineBrackets(inner[1]), ref: cleanHeadlineBrackets(inner[2]) };
    }
    return { title: cleanHeadlineBrackets(fallback), ref: "" };
  }

  function renderPillarSection(sectionTitle, bodyLines, sectionId) {
    const introLines = [];
    const items = [];
    let currentItem = null;

    for (const raw of bodyLines) {
      if (isHr(raw.trim())) continue;
      const topBullet = raw.match(/^[-*]\s+(.+)$/);
      const nestedBullet = raw.match(/^\s{2,}[-*]\s+(.+)$/);

      if (nestedBullet && currentItem) {
        currentItem.bullets.push(nestedBullet[1].trim());
      } else if (topBullet) {
        if (currentItem) items.push(currentItem);
        currentItem = { header: topBullet[1].trim(), bullets: [], extra: [], headerComplete: /\*\*:?\s*$/.test(topBullet[1].trim()) };
      } else if (currentItem && raw.trim()) {
        // Rejoin hard-wrapped headline lines (e.g., AI splitting "2\n026") before any nested bullets appear
        if (!currentItem.bullets.length && !currentItem.headerComplete) {
          const piece = raw.trim();
          const glue = /\d$/.test(currentItem.header) && /^\d/.test(piece) ? "" : " ";
          currentItem.header = currentItem.header + glue + piece;
          if (/\*\*:?\s*$/.test(piece)) currentItem.headerComplete = true;
        } else {
          currentItem.extra.push(raw.trim());
        }
      } else if (!currentItem) {
        introLines.push(raw);
      }
    }
    if (currentItem) items.push(currentItem);

    const pillarMatch = sectionTitle.match(/^(\d+)\.\s*(.+)$/);
    const headingHtml = pillarMatch
      ? `<h2 class="section-heading"><span class="section-num">${escapeHtml(pillarMatch[1])}. </span><span>${escapeHtml(pillarMatch[2])}</span></h2>`
      : `<h2 class="section-heading">${escapeHtml(sectionTitle)}</h2>`;

    const introHtml = introLines.some((l) => l.trim())
      ? `<div class="brief-prose section-intro">${renderMarkdownBlocks(introLines, "pillar")}</div>`
      : "";

    if (!items.length) {
      return `
        <section id="${sectionId}" class="brief-section" tabindex="-1">
          ${headingHtml}
          <div class="brief-prose">${renderMarkdownBlocks(bodyLines, "pillar")}</div>
        </section>
      `;
    }

    const entries = items
      .map((item) => {
        const { title, ref } = parseItemHeading(item.header);
        const facetsHtml = item.bullets
          .map((b) => {
            const m = b.match(/^\*\*([^*]+?):?\*\*:?\s*(.*)$/);
            if (m) {
              const label = m[1].replace(/:$/, "").trim();
              const content = m[2].trim();
              const isAction = /actionable|playbook|check/i.test(label);
              return `<div class="facet ${isAction ? "facet-action" : ""}"><span class="facet-label">${escapeHtml(label)}:</span> ${renderInline(content)}</div>`;
            }
            return `<div class="facet">${renderInline(b)}</div>`;
          })
          .join("");

        const extraHtml = item.extra.length
          ? `<div class="facet">${renderInline(item.extra.join(" "))}</div>`
          : "";

        return `
          <article class="entry">
            <div class="entry-rail">${ref ? escapeHtml(ref) : "Briefing note"}</div>
            <div class="entry-body">
              <h3 class="entry-title">${renderInline(title)}</h3>
              <div class="entry-facets">${facetsHtml}${extraHtml}</div>
            </div>
          </article>
        `;
      })
      .join("");

    return `
      <section id="${sectionId}" class="brief-section" tabindex="-1">
        ${headingHtml}
        ${introHtml}
        <div class="pillar-items">${entries}</div>
      </section>
    `;
  }

  function renderBriefMarkdown(markdown) {
    const lines = String(markdown || "").replace(/\r\n/g, "\n").split("\n");
    const sections = [];
    let current = null;

    for (const line of lines) {
      const h2Match = line.match(/^##\s+(.+)$/);
      if (h2Match) {
        if (current) sections.push(current);
        current = { title: h2Match[1].trim(), lines: [] };
      } else if (current) {
        current.lines.push(line);
      } else if (line.startsWith(">")) {
        current = { title: "", lines: [line], hideInNav: true };
      } else if (line.trim() && !line.startsWith("# ") && !isHr(line.trim())) {
        current = { title: "Overview", lines: [line] };
      }
    }
    if (current) sections.push(current);

    const renderedSections = sections.map((sec, idx) => {
      const id = `sec-${idx + 1}-${slugify(sec.title) || "section"}`;

      if (/^deep-dive spotlight/i.test(sec.title)) {
        return { id, navLabel: shortNavLabel(sec.title), hideInNav: false, html: renderSpotlightSection(sec.title, sec.lines, id) };
      }
      if (/^[1-5]\.\s+/.test(sec.title)) {
        return { id, navLabel: shortNavLabel(sec.title), hideInNav: false, html: renderPillarSection(sec.title, sec.lines, id) };
      }
      if (sec.hideInNav) {
        return { id, navLabel: "", hideInNav: true, html: `<div class="brief-lead-callout">${renderMarkdownBlocks(sec.lines, "lead")}</div>` };
      }

      const kind = /^at a glance/i.test(sec.title)
        ? "glance"
        : /^7-day compliance/i.test(sec.title)
          ? "calendar"
          : "generic";

      return {
        id,
        navLabel: shortNavLabel(sec.title),
        hideInNav: false,
        html: `
          <section id="${id}" class="brief-section" tabindex="-1">
            <h2 class="section-heading">${escapeHtml(sec.title)}</h2>
            ${renderMarkdownBlocks(sec.lines, kind)}
          </section>
        `,
      };
    });

    el.article.innerHTML = renderedSections.map((s) => s.html).join("");
    buildQuickJumpNav(renderedSections.filter((s) => !s.hideInNav));
  }

  /* ---------------- Scrollspy nav ---------------- */
  function buildQuickJumpNav(sections) {
    el.pillarNav.innerHTML = sections
      .map(
        (s, idx) =>
          `<a href="#${s.id}"${idx === 0 ? ' aria-current="true"' : ""}>${escapeHtml(s.navLabel)}</a>`
      )
      .join("");

    if (scrollSpyObserver) {
      scrollSpyObserver.disconnect();
      scrollSpyObserver = null;
    }

    const links = Array.from(el.pillarNav.querySelectorAll("a"));
    const sectionEls = sections.map((s) => document.getElementById(s.id)).filter(Boolean);

    if (window.CSS && CSS.supports("scroll-target-group", "auto")) {
      const syncAriaCurrent = () => {
        const currentLink = el.pillarNav.querySelector("a:target-current");
        if (!currentLink) return;
        links.forEach((link) => {
          link.setAttribute("aria-current", link === currentLink ? "true" : "false");
        });
        if (typeof currentLink.scrollIntoView === "function" && mobileMQ.matches) {
          currentLink.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
        }
      };
      syncAriaCurrent();
      document.removeEventListener("scrollend", syncAriaCurrent);
      document.addEventListener("scrollend", syncAriaCurrent, { passive: true });
      return;
    }

    if (links[0]) links[0].classList.add("target-current");
    scrollSpyObserver = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const activeHref = `#${entry.target.id}`;
          links.forEach((link) => {
            const isActive = link.getAttribute("href") === activeHref;
            link.classList.toggle("target-current", isActive);
            link.setAttribute("aria-current", isActive ? "true" : "false");
            if (isActive && typeof link.scrollIntoView === "function" && mobileMQ.matches) {
              link.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
            }
          });
        }
      },
      { rootMargin: "-15% 0px -70% 0px", threshold: 0 }
    );
    sectionEls.forEach((sec) => scrollSpyObserver.observe(sec));
  }

  /* ---------------- Sources drawer ---------------- */
  function renderSources(sources) {
    const valid = Array.isArray(sources)
      ? sources.filter((s) => s && typeof s.url === "string" && /^https?:\/\//i.test(s.url))
      : [];

    if (!valid.length) {
      el.sourcesDrawer.hidden = true;
      return;
    }

    el.sourcesCount.textContent = `${valid.length} links`;
    el.sourcesList.innerHTML = valid
      .map((src) => {
        let domain = "";
        try {
          domain = new URL(src.url).hostname.replace(/^www\./, "");
        } catch {
          domain = "";
        }
        const safeUrl = sanitizeUrl(src.url);
        const title = src.title || domain || safeUrl;
        return `
          <li>
            <a href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a>
            ${domain ? `<span class="source-domain">(${escapeHtml(domain)})</span>` : ""}
          </li>
        `;
      })
      .join("");
    el.sourcesDrawer.hidden = false;
  }

  /* ---------------- Filter / search with safe text-node highlights ---------------- */
  function clearHighlights(root) {
    root.querySelectorAll("mark.search-hit").forEach((mark) => {
      const parent = mark.parentNode;
      if (!parent) return;
      parent.replaceChild(document.createTextNode(mark.textContent || ""), mark);
      parent.normalize();
    });
  }

  function highlightMatches(root, queryLower) {
    let hitCount = 0;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        const tag = node.parentElement ? node.parentElement.tagName : "";
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "MARK") return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    const textNodes = [];
    let current;
    while ((current = walker.nextNode())) textNodes.push(current);

    for (const node of textNodes) {
      const text = node.nodeValue;
      const lower = text.toLowerCase();
      let idx = lower.indexOf(queryLower);
      if (idx === -1) continue;

      const frag = document.createDocumentFragment();
      let cursor = 0;
      while (idx !== -1) {
        if (idx > cursor) frag.appendChild(document.createTextNode(text.slice(cursor, idx)));
        const mark = document.createElement("mark");
        mark.className = "search-hit";
        mark.textContent = text.slice(idx, idx + queryLower.length);
        frag.appendChild(mark);
        hitCount += 1;
        cursor = idx + queryLower.length;
        idx = lower.indexOf(queryLower, cursor);
      }
      if (cursor < text.length) frag.appendChild(document.createTextNode(text.slice(cursor)));
      node.parentNode.replaceChild(frag, node);
    }
    return hitCount;
  }

  function applySearchFilter() {
    const query = el.searchInput.value.trim();
    el.searchClear.hidden = !query;
    clearHighlights(el.article);

    const sections = Array.from(el.article.querySelectorAll(".brief-section"));
    const entries = Array.from(el.article.querySelectorAll(".entry"));

    if (!query) {
      sections.forEach((s) => s.classList.remove("section-is-hidden"));
      entries.forEach((e) => e.classList.remove("is-filtered-out"));
      el.searchStatus.hidden = true;
      return;
    }

    const q = query.toLowerCase();
    let visibleSections = 0;

    sections.forEach((sec) => {
      const secEntries = Array.from(sec.querySelectorAll(".entry"));
      if (secEntries.length) {
        let matches = 0;
        secEntries.forEach((entry) => {
          const hit = entry.textContent.toLowerCase().includes(q);
          entry.classList.toggle("is-filtered-out", !hit);
          if (hit) matches += 1;
        });
        const show = matches > 0;
        sec.classList.toggle("section-is-hidden", !show);
        if (show) visibleSections += 1;
      } else {
        const hit = sec.textContent.toLowerCase().includes(q);
        sec.classList.toggle("section-is-hidden", !hit);
        if (hit) visibleSections += 1;
      }
    });

    const totalHits = highlightMatches(el.article, q);
    el.searchStatus.hidden = false;
    el.searchStatus.textContent =
      totalHits > 0
        ? `${totalHits} match${totalHits === 1 ? "" : "es"} across ${visibleSections} section${visibleSections === 1 ? "" : "s"} for “${query}”.`
        : `No matches found for “${query}”.`;
  }

  let searchTimer = null;
  el.searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(applySearchFilter, 80);
  });

  el.searchClear.addEventListener("click", () => {
    el.searchInput.value = "";
    applySearchFilter();
    el.searchInput.focus();
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (el.searchBox) el.searchBox.classList.add("is-open");
      el.searchInput.focus();
      el.searchInput.select();
    } else if (event.key === "Escape" && document.activeElement === el.searchInput && el.searchInput.value) {
      el.searchInput.value = "";
      applySearchFilter();
    }
  });

  /* ---------------- Print button ---------------- */
  el.printBtn.addEventListener("click", () => {
    const wasOpen = el.sourcesDrawer.open;
    if (!el.sourcesDrawer.hidden) el.sourcesDrawer.open = true;
    window.print();
    if (!wasOpen) {
      window.addEventListener("afterprint", () => {
        el.sourcesDrawer.open = false;
      }, { once: true });
    }
  });

  /* ---------------- Render issue & archive ---------------- */
  function estimateWordCount(issue) {
    if (typeof issue.word_count === "number" && issue.word_count > 0) return issue.word_count;
    return String(issue.markdown || "").trim().split(/\s+/).filter(Boolean).length;
  }

  function formatShortDate(issue) {
    const key = String(issue?.date_key || "");
    const m = key.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (m) {
      const dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
      return dt.toLocaleDateString("en-GB", {
        weekday: "short",
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
    }
    return issue?.date_label || key || "Issue";
  }

  function keepAcronymsTogether(text) {
    return String(text || "").replace(/\bInd AS (\d+)/g, "Ind\u00a0AS\u00a0$1").replace(/\bFY (\d{4}-\d{2})/g, "FY\u00a0$1");
  }

  function renderIssue(issue) {
    activeIssue = issue;
    if (!issue) {
      el.article.innerHTML =
        '<div class="empty-state">No briefing issues found yet. Run <code>generate_brief.py</code> to generate your first issue.</div>';
      el.pillarNav.innerHTML = "";
      el.sourcesDrawer.hidden = true;
      return;
    }

    const words = estimateWordCount(issue);
    const readMinutes = Math.max(1, Math.round(words / 225));
    const dateLabel = issue.date_label || issue.date_key || "Latest Issue";

    el.metaDate.textContent = dateLabel;
    el.metaReadtime.textContent = `${readMinutes} min read`;
    el.metaWords.textContent = `${words.toLocaleString("en-IN")} words`;
    el.metaUpdated.textContent = issue.generated_at ? `Updated ${issue.generated_at}` : "Updated —";
    el.sampleBadge.hidden = !issue.is_sample;

    el.heroTitle.textContent = `CA Daily Brief — ${formatShortDate(issue)}`;
    el.heroSubtitle.textContent = issue.spotlight_title
      ? keepAcronymsTogether(`Lead story: ${issue.spotlight_title}`)
      : "India macro, equity markets, tax & regulatory shifts, accounting standards, and property cues.";

    const modelText = issue.model ? `${issue.model}` : "Automated daily brief";
    el.footerModel.textContent = `${modelText} · Issue ${issue.date_key || "—"}`;

    renderBriefMarkdown(issue.markdown);
    renderSources(issue.sources);
    applySearchFilter();
    syncStickyOffsets();

    if (window.location.hash && window.location.hash.length > 1) {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target) target.scrollIntoView();
    } else {
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  function populateArchiveDropdown(selectedKey) {
    const list = issues.slice(0, 60);
    el.archiveSelect.innerHTML = "";
    if (!list.length) {
      const opt = document.createElement("option");
      opt.textContent = "No issues";
      el.archiveSelect.appendChild(opt);
      el.archiveSelect.disabled = true;
      return;
    }

    el.archiveSelect.disabled = false;
    list.forEach((issue, idx) => {
      const opt = document.createElement("option");
      opt.value = issue.date_key || String(idx);
      const label = formatShortDate(issue);
      opt.textContent = issue.is_sample ? `${label} (Sample)` : label;
      if (opt.value === selectedKey) opt.selected = true;
      el.archiveSelect.appendChild(opt);
    });
  }

  el.archiveSelect.addEventListener("change", () => {
    const found = issues.find((i) => i.date_key === el.archiveSelect.value);
    if (found) renderIssue(found);
  });

  function init() {
    issues.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
    const initial = issues[0] || null;
    populateArchiveDropdown(initial ? initial.date_key : "");
    renderIssue(initial);

    if (/^https?:$/.test(window.location.protocol)) {
      fetch("data/issues.json", { cache: "no-store" })
        .then((res) => (res.ok ? res.json() : null))
        .then((fresh) => {
          if (!Array.isArray(fresh) || !fresh.length) return;
          fresh.sort((a, b) => String(b.date_key || "").localeCompare(String(a.date_key || "")));
          const latestChanged =
            !activeIssue ||
            fresh[0].date_key !== activeIssue.date_key ||
            fresh[0].generated_at !== activeIssue.generated_at;
          if (latestChanged) {
            issues = fresh;
            populateArchiveDropdown(fresh[0].date_key);
            renderIssue(fresh[0]);
          }
        })
        .catch(() => {});
    }
  }

  init();
})();
