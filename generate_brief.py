#!/usr/bin/env python3
"""
ca-daily-brief pipeline — Comprehensive 30-Minute Executive Edition.

Fetches:
- 8 live market benchmarks + 7-day sparklines (Yahoo Finance public JSON, zero API key)
- 20 verified official, financial-press, tax, and Google News RSS feeds

Generates a ~5,000–6,500 word (~25–30 min read) daily CA monograph in two focused
passes so all 7 pillars, Deep-Dive Spotlight, Quick Hits Radar, and 7-Day Calendar
receive full institutional depth without truncation:
- Part A: At a Glance (7 rows), Deep-Dive Spotlight, Pillars 1–4
- Part B: Pillars 5–7, Quick Hits Radar (12–15 rapid items), 7-Day Compliance Calendar

Uses Google's direct Gemini API (GEMINI_API_KEY) by default (free-tier friendly,
auto-upgrading to google_search grounding whenever billing enables it), with optional
OpenRouter (OPENROUTER_API_KEY) fallback.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import feedparser
import requests

try:
    from zoneinfo import ZoneInfo

    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
ISSUES_DIR = DATA_DIR / "issues"
INDEX_JSON_PATH = DATA_DIR / "index.json"
LATEST_JS_PATH = DATA_DIR / "latest.js"

MAX_ARCHIVE_DAYS = 60
RSS_TIMEOUT_SECONDS = 20
API_TIMEOUT_SECONDS = 240
MAX_API_RETRIES = 4
MAX_SOURCES_STORED = 80

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_FREE_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]
DEFAULT_OPENROUTER_MODEL = "google/gemini-3.8-flash"

OPENROUTER_RESPONSES_URL = "https://openrouter.ai/api/v1/responses"
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; CA-Daily-Brief/2.0; "
        "+https://github.com/sumitmunne12-cell/ca-daily-brief)"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}

MARKET_SYMBOLS: list[dict[str, str]] = [
    {"id": "nifty", "label": "Nifty 50", "symbol": "^NSEI", "prefix": "", "suffix": ""},
    {"id": "sensex", "label": "Sensex", "symbol": "^BSESN", "prefix": "", "suffix": ""},
    {"id": "sp500", "label": "S&P 500", "symbol": "^GSPC", "prefix": "", "suffix": ""},
    {"id": "gold", "label": "Gold (oz)", "symbol": "GC=F", "prefix": "$", "suffix": ""},
    {"id": "usdinr", "label": "USD / INR", "symbol": "INR=X", "prefix": "₹", "suffix": ""},
    {"id": "brent", "label": "Brent Crude", "symbol": "BZ=F", "prefix": "$", "suffix": ""},
    {"id": "us10y", "label": "US 10Y Yield", "symbol": "^TNX", "prefix": "", "suffix": "%"},
    {"id": "dxy", "label": "DXY Index", "symbol": "DX-Y.NYB", "prefix": "", "suffix": ""},
]

# group="A" feeds Part A (Pillars 1-4 + Spotlight + Glance); group="B" feeds Part B (Pillars 5-7 + Radar + Calendar)
RSS_FEEDS: list[dict[str, Any]] = [
    # Primary Official Regulatory Feeds
    {"name": "RBI Press Releases", "url": "https://rbi.org.in/pressreleases_rss.xml", "region": "India", "group": "AB", "limit": 10},
    {"name": "RBI Notifications", "url": "https://rbi.org.in/notifications_rss.xml", "region": "India", "group": "AB", "limit": 10},
    {"name": "SEBI Circulars & Orders", "url": "https://www.sebi.gov.in/sebirss.xml", "region": "India", "group": "AB", "limit": 12},
    {"name": "US Federal Reserve Press Releases", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "region": "US", "group": "A", "limit": 10},
    # Premier Indian Tax & Financial Press Direct RSS
    {"name": "TaxGuru (Tax, GST, MCA, ITAT)", "url": "https://taxguru.in/feed/", "region": "India", "group": "AB", "limit": 20},
    {"name": "Economic Times Economy", "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms", "region": "India", "group": "A", "limit": 12},
    {"name": "Economic Times Markets", "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "region": "India", "group": "A", "limit": 12},
    {"name": "Mint Economy", "url": "https://www.livemint.com/rss/economy", "region": "India", "group": "A", "limit": 10},
    {"name": "Mint Markets", "url": "https://www.livemint.com/rss/markets", "region": "India", "group": "A", "limit": 10},
    # Focused Topic Feeds (Google News RSS — zero API key)
    {
        "name": "News: Global Macro (Fed, ECB, China, Gold, Oil)",
        "url": "https://news.google.com/rss/search?q=(Fed+OR+ECB+OR+BoJ+OR+%22US+Treasury%22+OR+Brent+OR+%22gold+price%22+OR+China+PMI)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "A", "limit": 12,
    },
    {
        "name": "News: FII/DII, Bonds, IPOs & Deals (M&A/PE)",
        "url": "https://news.google.com/rss/search?q=(%22FII%22+OR+%22DII%22+OR+IPO+OR+QIP+OR+%22M%26A%22+OR+%22private+equity%22)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Direct Tax, CBDT, TDS & ITR",
        "url": "https://news.google.com/rss/search?q=(CBDT+OR+%22Income+Tax%22+OR+TDS+OR+ITR+OR+%22Form+26AS%22+OR+%22Section+43B%22)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Tax Litigation (ITAT, HC, SC, Transfer Pricing)",
        "url": "https://news.google.com/rss/search?q=(ITAT+OR+%22High+Court%22+OR+%22Supreme+Court%22)+(%22income+tax%22+OR+%22transfer+pricing%22+OR+DTAA+OR+GST)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Indirect Tax, GST, CBIC & GSTAT",
        "url": "https://news.google.com/rss/search?q=(GST+OR+CBIC+OR+GSTAT+OR+GSTR+OR+%22input+tax+credit%22+OR+customs+OR+DGFT)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Corporate Law, MCA, Companies Act & ICAI",
        "url": "https://news.google.com/rss/search?q=(MCA+OR+%22Companies+Act%22+OR+ICAI+OR+ROCs+OR+%22corporate+governance%22)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 12,
    },
    {
        "name": "News: IBC, IBBI, NCLT, NCLAT & Insolvency",
        "url": "https://news.google.com/rss/search?q=(IBC+OR+IBBI+OR+NCLT+OR+NCLAT+OR+CIRP+OR+insolvency)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 10,
    },
    {
        "name": "News: FEMA, ODI, LRS, ECB & Cross-Border",
        "url": "https://news.google.com/rss/search?q=(FEMA+OR+ECB+OR+LRS+OR+ODI+OR+%22Enforcement+Directorate%22)+RBI+India+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 10,
    },
    {
        "name": "News: Ind AS, NFRA, Audit Standards & CARO",
        "url": "https://news.google.com/rss/search?q=(%22Ind+AS%22+OR+NFRA+OR+CARO+OR+%22statutory+audit%22+OR+%22internal+audit%22)+India+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 12,
    },
    {
        "name": "News: IFRS, IASB, FASB US GAAP, PCAOB & BRSR/ESG",
        "url": "https://news.google.com/rss/search?q=(IFRS+OR+IASB+OR+FASB+OR+PCAOB+OR+BRSR+OR+%22sustainability+disclosure%22)+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "B", "limit": 12,
    },
    {
        "name": "News: Real Estate, REITs, GCC Office, RERA & US CRE",
        "url": "https://news.google.com/rss/search?q=(REIT+OR+RERA+OR+%22GCC%22+office+OR+%22data+centre%22+OR+multifamily+OR+%22commercial+real+estate%22)+when:4d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "B", "limit": 12,
    },
]

SYSTEM_INSTRUCTION = """You are a senior macro strategist, markets editor, and financial analyst authoring "Daily Brief" — a rigorous, calm, institutional-grade morning intelligence briefing covering Indian & global macroeconomics, markets, deals, tax & litigation, corporate & securities regulation, accounting standards, and real estate.

AUDIENCE & TONE:
- Write for a sharp, finance-literate / CA-qualified reader following markets, policy, law, and financial reporting — NOT a practicing audit partner chasing client filings.
- Do NOT write "advise your clients", "client check", "CA Actionable", "audit committee briefing", or practice-management checklists. Focus purely on clear facts, underlying mechanics, earnings/valuation/tax implications, and second-order effects.

NON-NEGOTIABLE ACCURACY & CITATION STANDARDS:
1. Verify every figure, percentage, bps move, yield, FX rate, index close, circular/notification reference, case citation, and effective date strictly against the Verified Live Market Snapshot, official RSS feeds, and web search (when enabled).
2. NEVER fabricate circular numbers, case names, ITAT/HC/GSTAT rulings, statutory dates, index closes, URLs, or financial figures. If a sub-detail is absent from the feed snippet, write "details in full release" — never guess from memory.
3. Attach inline Markdown citations `[Publisher](EXACT_URL_FROM_FEED)` directly inside every analytical item's reference, every Spotlight subsection where a specific source is cited, and every Quick Hits Radar bullet. Copy URLs verbatim from the feed snapshot — prefer direct publisher URLs (rbi.org.in, sebi.gov.in, federalreserve.gov, taxguru.in, economictimes.indiatimes.com, livemint.com) over Google News redirect URLs whenever available.
4. Keep every pillar headline on ONE single line with NO square brackets `[` `]` around the headline itself (square brackets are only for Markdown source links `[Source](url)`).
5. Output ONLY clean Markdown using the EXACT section headings requested — no preamble, no meta-commentary, no trailing chat."""


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def format_entry_date(entry: Any) -> str:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc).astimezone(IST)
            return dt.strftime("%Y-%m-%d %H:%M IST")
        except Exception:
            pass
    return str(entry.get("published") or entry.get("updated") or "Recent").strip()


def fetch_market_pulse() -> list[dict[str, Any]]:
    pulse: list[dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; CA-Daily-Brief/2.0)"}

    for item in MARKET_SYMBOLS:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{item['symbol']}?range=10d&interval=1d"
        try:
            resp = requests.get(url, headers=headers, timeout=12)
            resp.raise_for_status()
            payload = resp.json()
            result = ((payload.get("chart") or {}).get("result") or [None])[0]
            if not result:
                continue
            closes_raw = (((result.get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
            closes = [round(float(c), 2) for c in closes_raw if c is not None]
            if not closes:
                continue
            meta = result.get("meta") or {}
            price = round(float(meta.get("regularMarketPrice") or closes[-1]), 2)
            prev = closes[-2] if len(closes) >= 2 else price
            chg = round(price - prev, 2)
            chg_pct = round((chg / prev) * 100, 2) if prev else 0.0
            series = closes[-7:]
            if series and abs(series[-1] - price) > 0.001:
                series[-1] = price

            pulse.append(
                {
                    "id": item["id"],
                    "label": item["label"],
                    "symbol": item["symbol"],
                    "price": price,
                    "change": chg,
                    "change_pct": chg_pct,
                    "prefix": item["prefix"],
                    "suffix": item["suffix"],
                    "series": series,
                }
            )
            print(f"[INFO] Market pulse {item['label']}: {price} ({chg_pct:+.2f}%)")
        except Exception as exc:
            print(f"[WARN] Market pulse failed for {item['label']}: {exc}", file=sys.stderr)

    return pulse


def fetch_rss_feeds() -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    feed_sections: list[dict[str, Any]] = []
    per_feed_sources: list[list[dict[str, str]]] = []

    for feed in RSS_FEEDS:
        items: list[dict[str, str]] = []
        feed_links: list[dict[str, str]] = []
        error_msg = ""
        limit = int(feed.get("limit", 12))
        try:
            resp = requests.get(feed["url"], headers=HTTP_HEADERS, timeout=RSS_TIMEOUT_SECONDS)
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            for entry in parsed.entries[:limit]:
                title = strip_html(str(entry.get("title", "")))
                link = str(entry.get("link", "")).strip()
                summary = strip_html(str(entry.get("summary", "") or entry.get("description", "")))
                if len(summary) > 220:
                    summary = summary[:217].rstrip() + "..."
                if not title:
                    continue
                items.append(
                    {
                        "title": title,
                        "published": format_entry_date(entry),
                        "link": link,
                        "summary": summary,
                    }
                )
                if link.startswith(("http://", "https://")):
                    feed_links.append({"title": f"{feed['name']}: {title}", "url": link})
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            print(f"[WARN] Failed {feed['name']}: {error_msg}", file=sys.stderr)

        print(f"[INFO] {feed['name']}: {len(items)} items" + (" (err)" if error_msg else ""))
        feed_sections.append({**feed, "items": items, "error": error_msg})
        per_feed_sources.append(feed_links)

    # Round-robin across all feeds so every pillar is evenly represented in Verified Sources
    balanced_sources: list[dict[str, str]] = []
    max_len = max((len(fl) for fl in per_feed_sources), default=0)
    for idx in range(max_len):
        for fl in per_feed_sources:
            if idx < len(fl):
                balanced_sources.append(fl[idx])

    return feed_sections, balanced_sources


def format_feeds_block(feed_sections: list[dict[str, Any]], group_letter: str) -> str:
    lines: list[str] = []
    for section in feed_sections:
        if group_letter not in str(section.get("group", "")):
            continue
        lines.append(f"### {section['name']} ({section['region']})")
        if section["error"]:
            lines.append(f"- [Feed unavailable: {section['error']}]")
        if not section["items"]:
            lines.append("- No items returned.")
        else:
            for item in section["items"]:
                summary_part = f" — {item['summary']}" if item["summary"] else ""
                url_part = f" | URL: {item['link']}" if item.get("link") else ""
                lines.append(f"- [{item['published']}] {item['title']}{summary_part}{url_part}")
        lines.append("")
    return "\n".join(lines).strip()


def format_market_block(market_pulse: list[dict[str, Any]]) -> str:
    if not market_pulse:
        return "- Live market snapshot unavailable; use only verified feed data."
    return "\n".join(
        f"- {m['label']}: {m['prefix']}{m['price']:,.2f}{m['suffix']} "
        f"({m['change_pct']:+.2f}% 1D, 7d range: {min(m['series']):,.2f}–{max(m['series']):,.2f})"
        for m in market_pulse
    )


def build_part_a_prompt(
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
) -> str:
    is_extended = now_ist.weekday() in (0, 5, 6)
    window = (
        "48–72 hour weekend/Monday lookback (explicitly state exact dates)"
        if is_extended
        else "past 24–48 hours (note exact date of each item)"
    )
    date_label = now_ist.strftime("%A, %d %B %Y")
    feeds_block = format_feeds_block(feed_sections, "A")
    market_block = format_market_block(market_pulse)

    return f"""Author **PART 1 of 2** of the comprehensive **Daily Brief** for **{date_label}** ({now_ist.strftime('%H:%M IST')}).
Target length for Part 1 alone: **2,400–3,000 words** of calm, analytical, zero-filler financial intelligence.
**Coverage window:** {window}.

## Verified Live Market Snapshot (use exact verified figures)
{market_block}

## Feed Snapshot (Part A: Regulators, TaxGuru, ET, Mint, Macro, Markets, Deals, Direct Tax, Litigation & GST)
{feeds_block}

## REQUIRED EXACT MARKDOWN STRUCTURE FOR PART 1

## At a Glance
A Markdown table with EXACT columns:
| Pillar | Development | Key Metric / Date | Takeaway |
Include **EXACTLY 7 rows** — one headline row for each pillar: Macroeconomics, Markets & Deals, Direct Tax & Litigation, Indirect Tax & GST, Corporate Law & SEBI, Accounting & ESG, Real Estate & Infra.

## Deep-Dive Spotlight: [Specific Compelling Title]
Write **500–650 words** on the single highest-impact development of the day with these EXACT three `###` subsections (NO playbook or action checklist):
### What Happened & Key Numbers
### How It Transmits
### Second-Order Effects & What to Watch

Now write Pillars 1 through 4. Include **4 deeply analyzed items per pillar** (16 full analytical items in Part 1).

## 1. Macroeconomics (India & Global)
## 2. Markets, FII/DII & Corporate Deals
## 3. Direct Tax & Litigation
## 4. Indirect Tax, GST & Customs

**MANDATORY ITEM FORMAT (keep headline on ONE single line, copy exact feed URL verbatim into `[Source](url)`):**
- **Short Specific Headline (Date · [Source](EXACT_FEED_URL)):**
  - **Numbers & Context:** Exact figures, bps/percentage changes, thresholds, prior comparisons, effective dates. If a detail is absent from the feed snippet, write "details in full release" — never guess from memory.
  - **Why It Matters:** Analytical financial-statement, earnings, valuation, tax, policy, or second-order market implications."""


def build_part_b_prompt(
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    part_a_excerpt: str,
) -> str:
    date_label = now_ist.strftime("%A, %d %B %Y")
    feeds_block = format_feeds_block(feed_sections, "B")
    market_block = format_market_block(market_pulse)

    return f"""Author **PART 2 of 2** of the comprehensive **Daily Brief** for **{date_label}**.
Target length for Part 2 alone: **2,100–2,700 words** of calm, analytical, zero-filler financial intelligence.
Do NOT repeat At a Glance, Spotlight, or Pillars 1–4.

Already covered in Part 1 (for awareness / non-duplication):
{part_a_excerpt[:900]}

## Verified Live Market Snapshot
{market_block}

## Feed Snapshot (Part B: Regulators, TaxGuru, MCA, ICAI, IBC/NCLT, FEMA, Ind AS/NFRA, IFRS/FASB/ESG, Real Estate)
{feeds_block}

## REQUIRED EXACT MARKDOWN STRUCTURE FOR PART 2

Write Pillars 5 through 7 with **4 deeply analyzed items per pillar** (12 full analytical items in Part 2). If a specific sub-area has no 24h announcement, include an imminent rule, consultation paper, or watchlist item honestly — never pad or invent.

## 5. Corporate Law, SEBI, IBC & FEMA
## 6. Accounting, Audit & ESG Reporting
## 7. Real Estate, REITs & Infrastructure

**MANDATORY ITEM FORMAT (keep headline on ONE single line, copy exact feed URL verbatim into `[Source](url)`):**
- **Short Specific Headline (Date · [Source](EXACT_FEED_URL)):**
  - **Numbers & Context:** Exact figures, effective dates, rules, thresholds, prior comparisons. If a detail is absent from the feed snippet, write "details in full release" — never guess from memory.
  - **Why It Matters:** Governance, disclosure, Ind AS / US GAAP / IFRS / BRSR, covenant, valuation, or broader market/sector implications.

## Quick Hits Radar
Include **12–15 rapid 1-line bullet alerts** covering notable headlines across India & global finance/tax/law/markets that did not get a full item above. Format each line strictly as:
- **Category:** Concise factual headline and key context ([Source](EXACT_FEED_URL), Date).

## Upcoming Dates & Macro Calendar
A Markdown table with EXACT columns:
| Date | Jurisdiction / Body | Event or Due Date | Why It Matters |
Include **6–8 imminent regulatory milestones, macro releases, or key dates** from {now_ist.strftime("%d %B %Y")} onward (always include exact DD Month YYYY dates)."""


def post_with_retry(
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    provider_name: str,
    max_retries: int = MAX_API_RETRIES,
) -> dict[str, Any]:
    retry_statuses = {429, 500, 502, 503, 504}
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=API_TIMEOUT_SECONDS)
            if resp.status_code in retry_statuses:
                body_preview = resp.text[:800]
                if resp.status_code == 429 and (
                    "check your plan and billing" in body_preview.lower()
                    or "limit: 0" in body_preview.lower()
                ):
                    raise RuntimeError(f"HTTP 429 QUOTA_EXHAUSTED: {body_preview}")
                wait = min(60, (2 ** attempt) * 3)
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait = max(wait, min(60, int(retry_after)))
                print(
                    f"[WARN] {provider_name} HTTP {resp.status_code} "
                    f"(attempt {attempt}/{max_retries}); retry in {wait}s...",
                    file=sys.stderr,
                )
                last_error = RuntimeError(f"HTTP {resp.status_code}: {body_preview}")
                if attempt < max_retries:
                    time.sleep(wait)
                    continue
                raise last_error
            if resp.status_code >= 400:
                raise RuntimeError(f"{provider_name} HTTP {resp.status_code}: {resp.text[:1000]}")
            return resp.json()
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries:
                wait = min(60, (2 ** attempt) * 3)
                print(f"[WARN] {provider_name} error ({exc}); retry in {wait}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            raise RuntimeError(f"{provider_name} failed after retries: {exc}") from exc

    raise RuntimeError(f"{provider_name} failed: {last_error}")


def normalize_sources(raw_sources: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    cleaned: list[dict[str, str]] = []
    for src in raw_sources:
        url = (src.get("url") or "").strip()
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        title = (src.get("title") or "").strip()
        if not title:
            title = urlparse(url).netloc.replace("www.", "") or url
        cleaned.append({"title": title[:160], "url": url})
    return cleaned


def _extract_gemini_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {json.dumps(data)[:500]}")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    chunks = [p["text"] for p in parts if p.get("thought") is not True and isinstance(p.get("text"), str)]
    markdown = "\n".join(chunks).strip()
    if not markdown:
        raise RuntimeError("Gemini returned empty text.")
    sources = []
    for chunk in (candidates[0].get("groundingMetadata") or {}).get("groundingChunks") or []:
        web = chunk.get("web") or {}
        if web.get("uri"):
            sources.append({"title": web.get("title") or "", "url": web["uri"]})
    return markdown, normalize_sources(sources)


def call_gemini_pass(
    prompt: str,
    api_key: str,
    model: str,
    *,
    pass_label: str,
    try_search: bool = True,
) -> tuple[str, list[dict[str, str]], str, bool]:
    """Run one Gemini pass; returns (markdown, sources, model_label, search_available)."""
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    candidate_models = [model] + [m for m in GEMINI_FREE_FALLBACK_MODELS if m != model]

    attempts: list[tuple[str, bool]] = []
    if try_search:
        for m in candidate_models:
            attempts.append((m, True))
    for m in candidate_models:
        attempts.append((m, False))

    search_blocked = not try_search
    last_err: Exception | None = None

    for idx, (m, use_search) in enumerate(attempts, start=1):
        url = f"{GEMINI_API_BASE_URL}/{m}:generateContent"
        prompt_text = (
            prompt
            if use_search
            else (
                prompt
                + "\n\nNOTE: Live web-search tool is disabled for this free-tier call. "
                "Rely strictly on the Verified Live Market Snapshot and RSS feeds above. "
                "Do NOT invent any missing figures or citations — state 'Not in today's feed snapshot — verify on official portal' when needed."
            )
        )
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
            "generationConfig": {"temperature": 0.25, "maxOutputTokens": 16384},
        }
        if use_search:
            payload["tools"] = [{"google_search": {}}]

        mode = "google_search" if use_search else "rss-free-tier"
        print(f"[INFO] [{pass_label}] Attempt {idx}/{len(attempts)}: model={m} mode={mode}")
        try:
            data = post_with_retry(
                url,
                headers=headers,
                payload=payload,
                provider_name=f"Gemini-{pass_label}({m}/{mode})",
                max_retries=1 if use_search else 3,
            )
            text, sources = _extract_gemini_response(data)
            return text, sources, f"{m} ({mode})", use_search
        except RuntimeError as exc:
            last_err = exc
            if use_search and "QUOTA_EXHAUSTED" in str(exc):
                search_blocked = True
                # Skip remaining search attempts quickly once billing block detected
                if "check your plan and billing" in str(exc).lower():
                    print(f"[INFO] [{pass_label}] Search grounding blocked on free tier; switching to RSS synthesis.", file=sys.stderr)
                    continue
            print(f"[WARN] [{pass_label}] {m}/{mode} failed: {str(exc)[:220]}", file=sys.stderr)
            continue

    raise RuntimeError(f"[{pass_label}] All Gemini attempts failed: {last_err}")


def call_openrouter_pass(prompt: str, api_key: str, model: str) -> tuple[str, list[dict[str, str]], str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/sumitmunne12-cell/ca-daily-brief",
        "X-Title": "CA Daily Brief",
    }
    payload = {
        "model": model,
        "instructions": SYSTEM_INSTRUCTION,
        "input": prompt,
        "temperature": 0.25,
        "max_output_tokens": 16384,
        "tools": [
            {
                "type": "openrouter:web_search",
                "parameters": {"engine": "native", "max_results": 10, "max_total_results": 25},
            }
        ],
    }
    data = post_with_retry(OPENROUTER_RESPONSES_URL, headers=headers, payload=payload, provider_name="OpenRouter")
    chunks: list[str] = []
    sources: list[dict[str, str]] = []
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        chunks.append(data["output_text"].strip())
    for item in data.get("output") or []:
        if item.get("type") != "message":
            continue
        for block in item.get("content") or []:
            if block.get("type") == "output_text" and isinstance(block.get("text"), str) and not chunks:
                chunks.append(block["text"])
            for ann in block.get("annotations") or []:
                if ann.get("type") == "url_citation" and ann.get("url"):
                    sources.append({"title": str(ann.get("title") or ""), "url": str(ann["url"])})
    text = "\n".join(chunks).strip()
    if not text:
        raise RuntimeError("OpenRouter returned empty output.")
    return text, normalize_sources(sources), str(data.get("model") or model)


def resolve_provider() -> tuple[str, str, str]:
    requested = os.getenv("AI_PROVIDER", "").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    openrouter_model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip() or DEFAULT_OPENROUTER_MODEL

    if requested == "gemini":
        if not gemini_key:
            raise RuntimeError("AI_PROVIDER=gemini requires GEMINI_API_KEY.")
        return "gemini", gemini_key, gemini_model
    if requested == "openrouter":
        if not openrouter_key:
            raise RuntimeError("AI_PROVIDER=openrouter requires OPENROUTER_API_KEY.")
        return "openrouter", openrouter_key, openrouter_model
    if gemini_key:
        return "gemini", gemini_key, gemini_model
    if openrouter_key:
        return "openrouter", openrouter_key, openrouter_model
    raise RuntimeError("Set GEMINI_API_KEY or OPENROUTER_API_KEY.")


def strip_unverified_links(markdown: str, allowed_urls: set[str]) -> str:
    """Anti-hallucination guardrail: downgrade any inline [text](url) whose URL was not actually fetched."""
    def _replace(match: re.Match[str]) -> str:
        label, url = match.group(1), match.group(2).strip()
        if url in allowed_urls:
            return match.group(0)
        return label

    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", _replace, markdown)


def sanitize_markdown(markdown: str) -> str:
    text = markdown.replace("\r\n", "\n")
    text = re.sub(
        r"(^- \*\*[^\n*]+?)\n([^\n]+?\*\*:?\s*)$",
        lambda m: f"{m.group(1)}{'' if m.group(1)[-1].isdigit() and m.group(2)[0].isdigit() else ' '}{m.group(2)}",
        text,
        flags=re.MULTILINE,
    )
    # Strip literal [Title] wrapper only when NOT followed by (http...)
    text = re.sub(r"^(-\s+\*\*)\[([^\]]+)\](?!\()([^*\n]*\*\*:?)", r"\1\2\3", text, flags=re.MULTILINE)
    return text.strip()


def extract_spotlight_title(markdown: str) -> str:
    match = re.search(r"^##\s+Deep-Dive Spotlight:\s*(.+)$", markdown, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def count_words(markdown: str) -> int:
    text = re.sub(r"https?://\S+", "", markdown)
    text = re.sub(r"\|[-: ]+\|", " ", text)
    return len(re.findall(r"[A-Za-z0-9₹$€£]+(?:[-'/.,][A-Za-z0-9]+)*", text))


def load_index() -> list[dict[str, Any]]:
    if not INDEX_JSON_PATH.exists():
        return []
    try:
        data = json.loads(INDEX_JSON_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [i for i in data if isinstance(i, dict) and i.get("date_key")]
    except Exception as exc:
        print(f"[WARN] Could not parse existing index.json: {exc}", file=sys.stderr)
    return []


def save_issue_split(new_issue: dict[str, Any], now_ist: datetime) -> list[dict[str, Any]]:
    """
    Per-day JSON architecture:
    - data/issues/YYYY-MM-DD.json (one small file per day, append-only Git commits)
    - data/index.json (tiny 60-day manifest for instant archive dropdown loading)
    - data/latest.js (only today's single issue + index for fast offline file:// & 0-spinner load)
    """
    ISSUES_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = (now_ist.date() - timedelta(days=MAX_ARCHIVE_DAYS - 1)).isoformat()

    # Write today's standalone issue JSON
    issue_path = ISSUES_DIR / f"{new_issue['date_key']}.json"
    issue_json = json.dumps(new_issue, ensure_ascii=False, indent=2) + "\n"
    issue_path.write_text(issue_json, encoding="utf-8")

    # Prune old per-day files beyond rolling 60-day window
    for existing_file in ISSUES_DIR.glob("*.json"):
        if existing_file.stem < cutoff:
            existing_file.unlink(missing_ok=True)

    # Update tiny manifest index.json
    index_entries = [
        item for item in load_index()
        if item.get("date_key", "") >= cutoff and item.get("date_key") != new_issue["date_key"]
    ]
    index_entries.append(
        {
            "date_key": new_issue["date_key"],
            "date_label": new_issue["date_label"],
            "generated_at": new_issue["generated_at"],
            "word_count": new_issue["word_count"],
            "spotlight_title": new_issue.get("spotlight_title", ""),
            "is_sample": bool(new_issue.get("is_sample", False)),
        }
    )
    index_entries.sort(key=lambda x: str(x["date_key"]), reverse=True)
    index_entries = index_entries[:MAX_ARCHIVE_DAYS]

    index_json = json.dumps(index_entries, ensure_ascii=False, indent=2) + "\n"
    INDEX_JSON_PATH.write_text(index_json, encoding="utf-8")

    LATEST_JS_PATH.write_text(
        "// Auto-generated by generate_brief.py — single latest issue + tiny index.\n"
        f"window.CA_BRIEF_INDEX = {index_json.rstrip()};\n"
        f"window.CA_BRIEF_LATEST = {issue_json.rstrip()};\n",
        encoding="utf-8",
    )
    return index_entries


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate the 30-minute CA Daily Brief monograph.")
    p.add_argument("--dry-run", action="store_true", help="Test market quotes & all 20 RSS feeds without calling AI.")
    p.add_argument("--keep-sample", action="store_true", help="Preserve sample entries.")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    now_ist = datetime.now(IST)
    date_key = now_ist.strftime("%Y-%m-%d")
    date_label = now_ist.strftime("%A, %d %B %Y")
    generated_at = now_ist.strftime("%d %b %Y, %I:%M %p IST")

    print(f"[INFO] Starting CA Daily Brief 30-min edition for {date_key} ({generated_at})")
    market_pulse = fetch_market_pulse()
    feed_sections, rss_sources = fetch_rss_feeds()
    prompt_a = build_part_a_prompt(now_ist, feed_sections, market_pulse)
    prompt_b = build_part_b_prompt(now_ist, feed_sections, market_pulse, "")

    if args.dry_run:
        print(
            f"[INFO] Dry run OK | Market quotes: {len(market_pulse)} | RSS feeds: {len(feed_sections)} "
            f"| Total links: {len(rss_sources)} | Part A: {len(prompt_a):,} chars | Part B: {len(prompt_b):,} chars"
        )
        return 0

    provider, api_key, model = resolve_provider()
    print(f"[INFO] Generating 2-pass monograph via provider={provider} model={model}...")

    if provider == "gemini":
        part_a_md, src_a, model_a, search_ok = call_gemini_pass(prompt_a, api_key, model, pass_label="PartA", try_search=True)
        print(f"[INFO] Part A done ({count_words(part_a_md):,} words via {model_a})")
        prompt_b = build_part_b_prompt(now_ist, feed_sections, market_pulse, part_a_md)
        # Brief pause to respect free-tier RPM
        time.sleep(4)
        part_b_md, src_b, model_b, _ = call_gemini_pass(prompt_b, api_key, model, pass_label="PartB", try_search=search_ok)
        print(f"[INFO] Part B done ({count_words(part_b_md):,} words via {model_b})")
        web_sources = src_a + src_b
        resolved_model = model_a if model_a == model_b else f"{model_a} + {model_b}"
    else:
        part_a_md, src_a, model_a = call_openrouter_pass(prompt_a, api_key, model)
        prompt_b = build_part_b_prompt(now_ist, feed_sections, market_pulse, part_a_md)
        part_b_md, src_b, _ = call_openrouter_pass(prompt_b, api_key, model)
        web_sources = src_a + src_b
        resolved_model = model_a

    markdown = sanitize_markdown(f"{part_a_md}\n\n{part_b_md}")
    allowed_urls = {s["url"] for s in normalize_sources(web_sources + rss_sources)}
    # Also include every raw fetched URL (beyond MAX_SOURCES_STORED) for inline verification
    for sec in feed_sections:
        for it in sec.get("items", []):
            if it.get("link", "").startswith(("http://", "https://")):
                allowed_urls.add(it["link"])
    markdown = strip_unverified_links(markdown, allowed_urls)
    inline_link_count = len(re.findall(r"\]\(https?://", markdown))
    combined_sources = normalize_sources(web_sources + rss_sources)[:MAX_SOURCES_STORED]
    word_count = count_words(markdown)

    new_issue: dict[str, Any] = {
        "date_key": date_key,
        "date_label": date_label,
        "generated_at": generated_at,
        "word_count": word_count,
        "inline_citations": inline_link_count,
        "model": resolved_model,
        "provider": provider,
        "is_sample": False,
        "spotlight_title": extract_spotlight_title(markdown),
        "market_pulse": market_pulse,
        "markdown": markdown,
        "sources": combined_sources,
    }

    saved_index = save_issue_split(new_issue, now_ist)
    print(
        f"[INFO] Saved data/issues/{date_key}.json ({word_count:,} words, "
        f"{inline_link_count} verified inline citations, {len(combined_sources)} sources). "
        f"Archive count: {len(saved_index)}."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
