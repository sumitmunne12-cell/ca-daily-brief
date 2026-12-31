#!/usr/bin/env python3
"""
ca-daily-brief pipeline.

Fetches official RBI, SEBI, and US Federal Reserve RSS feeds, calls either
Google's direct Gemini API (default, free-tier friendly with Google Search
grounding) or OpenRouter's Responses API (optional fallback with native web
search), and updates the rolling 60-day archive in data/issues.json and
data/issues.js.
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

# Windows-safe timezone handling (tzdata may be absent on some Windows Python installs)
try:
    from zoneinfo import ZoneInfo

    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
ISSUES_JSON_PATH = DATA_DIR / "issues.json"
ISSUES_JS_PATH = DATA_DIR / "issues.js"

MAX_ARCHIVE_DAYS = 60
RSS_TIMEOUT_SECONDS = 20
MAX_ITEMS_PER_FEED = 12
API_TIMEOUT_SECONDS = 180
MAX_API_RETRIES = 4

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_FREE_FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]
DEFAULT_OPENROUTER_MODEL = "google/gemini-3.8-flash"

OPENROUTER_RESPONSES_URL = "https://openrouter.ai/api/v1/responses"
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; CA-Daily-Brief/1.0; "
        "+https://github.com/ca-daily-brief)"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}

RSS_FEEDS: list[dict[str, str]] = [
    {
        "name": "RBI Press Releases",
        "url": "https://rbi.org.in/pressreleases_rss.xml",
        "region": "India",
    },
    {
        "name": "RBI Notifications",
        "url": "https://rbi.org.in/notifications_rss.xml",
        "region": "India",
    },
    {
        "name": "SEBI Circulars & Orders",
        "url": "https://www.sebi.gov.in/sebirss.xml",
        "region": "India",
    },
    {
        "name": "US Federal Reserve Press Releases",
        "url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "region": "US",
    },
    # Free public news RSS feeds (used as primary web coverage when search grounding is unavailable on free tier)
    {
        "name": "News: India Macro, RBI & Yields",
        "url": "https://news.google.com/rss/search?q=(RBI+OR+G-Sec+OR+%2210-year+yield%22+OR+rupee+OR+CPI+OR+GDP)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India",
    },
    {
        "name": "News: Indian Equity Markets & FII/DII",
        "url": "https://news.google.com/rss/search?q=(Nifty+OR+Sensex+OR+%22FII%22+OR+%22DII%22+OR+%22quarterly+earnings%22)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India",
    },
    {
        "name": "News: CBDT, GST, ICAI, MCA & Tax Rulings",
        "url": "https://news.google.com/rss/search?q=(CBDT+OR+GST+OR+ICAI+OR+MCA+OR+ITAT+OR+GSTAT+OR+SEBI)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India",
    },
    {
        "name": "News: Ind AS, IFRS, US GAAP & NFRA",
        "url": "https://news.google.com/rss/search?q=(%22Ind+AS%22+OR+NFRA+OR+IFRS+OR+FASB+OR+ASU+OR+%22audit+standard%22)+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global",
    },
    {
        "name": "News: India & US Real Estate / REITs",
        "url": "https://news.google.com/rss/search?q=(%22REIT%22+OR+RERA+OR+%22GCC%22+office+OR+%22multifamily%22+cap+rate)+when:4d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global",
    },
]

SYSTEM_INSTRUCTION = """You are a senior Indian Chartered Accountant, macro strategist, and financial editor writing "CA Daily Brief" — a sharp, institutional-grade 10-minute morning briefing for practicing CAs, CFOs, auditors, tax advisors, and finance leaders in India (with key US/global cross-border cues).

NON-NEGOTIABLE ACCURACY RULES:
1. Verify every figure, percentage, bps move, yield, FX rate, index close, circular number, notification reference, court citation, and effective date using live web search and the provided official RSS feed items.
2. NEVER fabricate circular numbers, case citations, ITAT/HC/GSTAT rulings, statutory dates, index closes, or FII/DII numbers. If a specific figure cannot be verified, explicitly state "Not verified / awaiting official release" rather than guessing.
3. Explicitly note the date of every item. On weekends or market holidays, expand the lookback window to 48-72 hours and state that clearly.
4. Keep the total briefing between 2,000 and 2,500 words (~10-minute read). Be dense, analytical, and free of filler.
5. Output ONLY the clean Markdown briefing following the EXACT structure specified below — no preamble, no meta-commentary, no trailing chat text."""


def strip_html(raw: str) -> str:
    """Remove HTML tags and normalize whitespace for RSS summaries."""
    if not raw:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def format_entry_date(entry: Any) -> str:
    """Extract a readable date string from a feedparser entry."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc).astimezone(IST)
            return dt.strftime("%Y-%m-%d %H:%M IST")
        except Exception:
            pass
    return str(entry.get("published") or entry.get("updated") or "Date unspecified").strip()


def fetch_rss_feeds() -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Fetch all official regulatory RSS feeds with per-feed fault tolerance."""
    feed_sections: list[dict[str, Any]] = []
    rss_sources: list[dict[str, str]] = []

    for feed in RSS_FEEDS:
        items: list[dict[str, str]] = []
        error_msg = ""
        try:
            resp = requests.get(
                feed["url"],
                headers=HTTP_HEADERS,
                timeout=RSS_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            for entry in parsed.entries[:MAX_ITEMS_PER_FEED]:
                title = strip_html(str(entry.get("title", "")))
                link = str(entry.get("link", "")).strip()
                summary = strip_html(str(entry.get("summary", "") or entry.get("description", "")))
                if len(summary) > 320:
                    summary = summary[:317].rstrip() + "..."
                if not title:
                    continue
                item = {
                    "title": title,
                    "published": format_entry_date(entry),
                    "link": link,
                    "summary": summary,
                }
                items.append(item)
                if link and link.startswith(("http://", "https://")):
                    rss_sources.append({"title": f"{feed['name']}: {title}", "url": link})
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            print(f"[WARN] Failed to fetch {feed['name']} ({feed['url']}): {error_msg}", file=sys.stderr)

        print(f"[INFO] {feed['name']}: {len(items)} items fetched" + (" (with error)" if error_msg else ""))
        feed_sections.append(
            {
                "name": feed["name"],
                "region": feed["region"],
                "url": feed["url"],
                "items": items,
                "error": error_msg,
            }
        )

    return feed_sections, rss_sources


MARKET_SYMBOLS: list[dict[str, str]] = [
    {"id": "nifty", "label": "Nifty 50", "symbol": "^NSEI", "prefix": "", "suffix": "", "decimals": "2"},
    {"id": "sensex", "label": "Sensex", "symbol": "^BSESN", "prefix": "", "suffix": "", "decimals": "2"},
    {"id": "usdinr", "label": "USD / INR", "symbol": "INR=X", "prefix": "₹", "suffix": "", "decimals": "2"},
    {"id": "brent", "label": "Brent Crude", "symbol": "BZ=F", "prefix": "$", "suffix": "", "decimals": "2"},
    {"id": "us10y", "label": "US 10Y Yield", "symbol": "^TNX", "prefix": "", "suffix": "%", "decimals": "2"},
    {"id": "dxy", "label": "DXY Index", "symbol": "DX-Y.NYB", "prefix": "", "suffix": "", "decimals": "2"},
]


def fetch_market_pulse() -> list[dict[str, Any]]:
    """Fetch free public 7-day market quotes & sparklines from Yahoo Finance (no API key required)."""
    pulse: list[dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; CA-Daily-Brief/1.0)"}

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
            # Ensure sparkline ends on latest live price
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


def build_prompt(
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]] | None = None,
) -> str:
    """Build the structured prompt enforcing all CA Daily Brief sections."""
    weekday = now_ist.weekday()  # 5=Sat, 6=Sun, 0=Mon
    is_extended_window = weekday in (0, 5, 6)
    window_note = (
        "48-72 hour weekend/Monday lookback (explicitly state exact item dates)"
        if is_extended_window
        else "past 24 hours (expand to 48-72 hours only if India/US markets were closed on a holiday, explicitly noting item dates)"
    )

    rss_lines: list[str] = []
    for section in feed_sections:
        rss_lines.append(f"### {section['name']} ({section['region']})")
        if section["error"]:
            rss_lines.append(f"- [Feed fetch note: {section['error']}; verify directly via web search]")
        if not section["items"]:
            rss_lines.append("- No items returned from RSS feed.")
        else:
            for item in section["items"][:8]:
                summary_part = f" — {item['summary']}" if item["summary"] else ""
                link_part = f" ({item['link']})" if item["link"] else ""
                rss_lines.append(f"- [{item['published']}] {item['title']}{summary_part}{link_part}")
        rss_lines.append("")

    rss_block = "\n".join(rss_lines).strip()
    market_lines = []
    for m in (market_pulse or []):
        market_lines.append(
            f"- {m['label']}: {m['prefix']}{m['price']:,.2f}{m['suffix']} "
            f"({m['change_pct']:+.2f}% 1D, 7d range: {min(m['series']):,.2f}–{max(m['series']):,.2f})"
        )
    market_block = (
        "\n".join(market_lines)
        if market_lines
        else "- Live market snapshot unavailable; cite only verified figures from RSS feeds."
    )
    date_label = now_ist.strftime("%A, %d %B %Y")
    timestamp_label = now_ist.strftime("%Y-%m-%d %H:%M IST")

    return f"""Prepare the **CA Daily Brief** for **{date_label}** (generated at {timestamp_label}).

**Coverage Window:** {window_note}. India is primary; pair with key US/global cues that move Indian rates, FX, earnings, compliance, accounting, or real estate capital flows.

Use live web search extensively (when available) to gather verified figures for Indian & US markets, macro releases, CBDT/GST/MCA/ICAI/SEBI updates, court/tribunal rulings (HC/ITAT/GSTAT), Ind AS/US GAAP/IFRS/NFRA developments, and India/US real estate cues — combined with the verified market snapshot and official RSS feeds below.

## Verified Live Market Snapshot (use exact numbers below)
{market_block}

## Official RSS Feed Snapshot
{rss_block}

## REQUIRED EXACT MARKDOWN STRUCTURE (2,000–2,500 words total)

Start directly with:

## At a Glance
A Markdown table with EXACT columns:
| Pillar | Development | Core Metric / Effective Date | Primary CA Impact |
Include the top 5 cross-pillar developments (one concise row per major development).

## Deep-Dive Spotlight: [Specific Compelling Title]
Write 350–450 words on the single highest-impact development of the day using these EXACT four `###` subsections:
### What Happened & Key Numbers
### Transmission Mechanism
### Second-Order Effects & Watchpoints
### CA Playbook

Now write the five analytical pillars using these EXACT `##` headings. Include 2–3 deeply analyzed items per pillar. If a pillar genuinely has no material 24h update, state that honestly in one line and analyze the most imminent upcoming rule, effective date, or watchlist trigger instead of padding.

## 1. Macroeconomics (India & US/Global)
(Cover relevant verified updates across RBI policy/liquidity, CPI/WPI, GDP, 10Y G-Sec, INR/USD, Brent crude; US Fed, US CPI/jobs, 10Y Treasury, DXY.)

## 2. Micro & Equity Markets
(Cover Nifty/Sensex, sector leaders/laggards, FII/DII cash & F&O flows, corporate earnings/margin/capex trends, key US equity cues.)

## 3. CA Regulatory & Tax (ICAI, CBDT, GST, MCA, SEBI)
(Cover circulars, notifications, statutory due dates, ITAT/HC/GSTAT rulings, Income-tax Act / GST / MCA / SEBI updates.)

## 4. Accounting Standards (Ind AS, US GAAP, IFRS)
(Cover Ind AS amendments, FASB US GAAP ASUs, IASB IFRS updates, NFRA/ICAI audit standards.)

## 5. Real Estate & Property Sector
(Cover India office/GCC leasing, REITs/SM REITs, residential inventory/RERA, developer funding; US multifamily cap rates, vacancy, rent growth, and debt refinancing cues.)

**MANDATORY ITEM FORMAT inside all 5 pillars:**
Every item MUST use this exact nested bullet format (do NOT include square brackets `[` `]` around the headline, and keep the entire headline on ONE single line):
- **Short Specific Headline (Date / Circular or Source Ref):**
  - **Key Numbers & Context:** Exact figures, bps/percentage changes, prior comparisons, effective dates/thresholds.
  - **Analytical Impact:** Financial statement, margin, valuation, tax/ITC, or audit impact including second-order effects.
  - **CA Actionable:** Concrete client check, reconciliation step, or watchpoint.

End with:

## 7-Day Compliance & Macro Calendar
A Markdown table with EXACT columns:
| Date | Jurisdiction / Body | Event or Due Date | Why It Matters |
Include 4–6 imminent statutory deadlines, regulatory milestones, or high-impact macro triggers in the next 7 days from {now_ist.strftime("%d %B %Y")}."""


def post_with_retry(
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    provider_name: str,
    max_retries: int = MAX_API_RETRIES,
) -> dict[str, Any]:
    """POST JSON with exponential backoff on transient 429/5xx/network errors."""
    retry_statuses = {429, 500, 502, 503, 504}
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=API_TIMEOUT_SECONDS,
            )
            if resp.status_code in retry_statuses:
                body_preview = resp.text[:800]
                # Hard quota / free-tier billing restriction: fail immediately so fallback can trigger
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
                    f"[WARN] {provider_name} returned HTTP {resp.status_code} "
                    f"(attempt {attempt}/{max_retries}); retrying in {wait}s...",
                    file=sys.stderr,
                )
                last_error = RuntimeError(f"HTTP {resp.status_code}: {body_preview}")
                if attempt < max_retries:
                    time.sleep(wait)
                    continue
                raise last_error

            if resp.status_code >= 400:
                raise RuntimeError(
                    f"{provider_name} API error HTTP {resp.status_code}: {resp.text[:1000]}"
                )
            return resp.json()
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries:
                wait = min(60, (2 ** attempt) * 3)
                print(
                    f"[WARN] {provider_name} request error ({exc}) "
                    f"(attempt {attempt}/{max_retries}); retrying in {wait}s...",
                    file=sys.stderr,
                )
                time.sleep(wait)
                continue
            raise RuntimeError(f"{provider_name} request failed after retries: {exc}") from exc

    raise RuntimeError(f"{provider_name} failed: {last_error}")


def normalize_sources(raw_sources: list[dict[str, str]]) -> list[dict[str, str]]:
    """Deduplicate sources by URL and allow only clean http(s) links."""
    seen: set[str] = set()
    cleaned: list[dict[str, str]] = []
    for src in raw_sources:
        url = (src.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        if url in seen:
            continue
        seen.add(url)
        title = (src.get("title") or "").strip()
        if not title:
            parsed = urlparse(url)
            title = parsed.netloc.replace("www.", "") or url
        cleaned.append({"title": title[:160], "url": url})
    return cleaned


def _extract_gemini_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    """Parse markdown text and optional Google Search grounding citations."""
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {json.dumps(data)[:600]}")

    candidate = candidates[0]
    parts = (candidate.get("content") or {}).get("parts") or []
    text_chunks: list[str] = []
    for part in parts:
        if part.get("thought") is True:
            continue
        if isinstance(part.get("text"), str):
            text_chunks.append(part["text"])

    markdown = "\n".join(text_chunks).strip()
    if not markdown:
        raise RuntimeError("Gemini returned empty briefing text.")

    sources: list[dict[str, str]] = []
    grounding = candidate.get("groundingMetadata") or {}
    for chunk in grounding.get("groundingChunks") or []:
        web = chunk.get("web") or {}
        uri = web.get("uri") or ""
        title = web.get("title") or ""
        if uri:
            sources.append({"title": title, "url": uri})

    return markdown, normalize_sources(sources)


def call_gemini_api(prompt: str, api_key: str, model: str) -> tuple[str, list[dict[str, str]], str]:
    """Call Google's Gemini API, gracefully falling back to free-tier RSS synthesis if search grounding requires billing."""
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    # Build ordered attempt plan:
    # 1. Requested model WITH google_search grounding (best when enabled on account)
    # 2. Free-tier fallback models WITH google_search (works on 2.5 models if permitted)
    # 3. Requested + fallback models WITHOUT google_search (100% free tier using live RSS + Google News feeds)
    candidate_models = [model] + [m for m in GEMINI_FREE_FALLBACK_MODELS if m != model]
    attempts: list[tuple[str, bool]] = [(model, True)]
    for m in candidate_models[1:]:
        attempts.append((m, True))
    for m in candidate_models:
        attempts.append((m, False))

    last_err: Exception | None = None
    for idx, (attempt_model, use_search) in enumerate(attempts, start=1):
        url = f"{GEMINI_API_BASE_URL}/{attempt_model}:generateContent"
        prompt_text = (
            prompt
            if use_search
            else (
                prompt
                + "\n\nNOTE: Live web-search tool is disabled for this free-tier call. "
                "Rely strictly on the official regulatory RSS feeds and live news RSS snapshots above. "
                "Do NOT invent or extrapolate any figures, index levels, yields, or citations absent from those feeds — "
                "explicitly state 'Not included in today's feed snapshot — verify on official portal' whenever a specific metric is missing."
            )
        )
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
            "generationConfig": {"temperature": 0.25, "maxOutputTokens": 16384},
        }
        if use_search:
            payload["tools"] = [{"google_search": {}}]

        mode = "google_search" if use_search else "rss-only-free-tier"
        print(f"[INFO] Attempt {idx}/{len(attempts)}: model={attempt_model} mode={mode}")
        try:
            data = post_with_retry(
                url,
                headers=headers,
                payload=payload,
                provider_name=f"Gemini({attempt_model}/{mode})",
                max_retries=2 if use_search else MAX_API_RETRIES,
            )
            markdown, sources = _extract_gemini_response(data)
            return markdown, sources, f"{attempt_model} ({mode})"
        except RuntimeError as exc:
            last_err = exc
            print(
                f"[WARN] Attempt {attempt_model}/{mode} failed: {str(exc)[:260]}",
                file=sys.stderr,
            )
            continue

    raise RuntimeError(f"All Gemini attempts failed. Last error: {last_err}")


def call_openrouter_api(prompt: str, api_key: str, model: str) -> tuple[str, list[dict[str, str]], str]:
    """Optional fallback: call OpenRouter Responses API with native web search."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/ca-daily-brief",
        "X-Title": "CA Daily Brief",
    }
    payload: dict[str, Any] = {
        "model": model,
        "instructions": SYSTEM_INSTRUCTION,
        "input": prompt,
        "temperature": 0.25,
        "max_output_tokens": 16384,
        "tools": [
            {
                "type": "openrouter:web_search",
                "parameters": {
                    "engine": "native",
                    "max_results": 10,
                    "max_total_results": 25,
                },
            }
        ],
    }

    data = post_with_retry(
        OPENROUTER_RESPONSES_URL,
        headers=headers,
        payload=payload,
        provider_name="OpenRouter",
    )

    text_chunks: list[str] = []
    raw_sources: list[dict[str, str]] = []

    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        text_chunks.append(data["output_text"].strip())

    for item in data.get("output") or []:
        if item.get("type") != "message":
            continue
        for block in item.get("content") or []:
            if block.get("type") == "output_text" and isinstance(block.get("text"), str):
                if not text_chunks:
                    text_chunks.append(block["text"])
            for ann in block.get("annotations") or []:
                if ann.get("type") == "url_citation" and ann.get("url"):
                    raw_sources.append(
                        {"title": str(ann.get("title") or ""), "url": str(ann["url"])}
                    )

    markdown = "\n".join(text_chunks).strip()
    if not markdown:
        raise RuntimeError(f"OpenRouter returned empty output: {json.dumps(data)[:600]}")

    resolved_model = str(data.get("model") or model)
    return markdown, normalize_sources(raw_sources), resolved_model


def resolve_provider() -> tuple[str, str, str]:
    """Select Gemini (default) or OpenRouter based on environment configuration."""
    requested = os.getenv("AI_PROVIDER", "").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    openrouter_model = (
        os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip() or DEFAULT_OPENROUTER_MODEL
    )

    if requested == "gemini":
        if not gemini_key:
            raise RuntimeError("AI_PROVIDER=gemini requires GEMINI_API_KEY to be set.")
        return "gemini", gemini_key, gemini_model

    if requested == "openrouter":
        if not openrouter_key:
            raise RuntimeError("AI_PROVIDER=openrouter requires OPENROUTER_API_KEY to be set.")
        return "openrouter", openrouter_key, openrouter_model

    if gemini_key:
        return "gemini", gemini_key, gemini_model
    if openrouter_key:
        return "openrouter", openrouter_key, openrouter_model

    raise RuntimeError(
        "No API key found. Set GEMINI_API_KEY (recommended, free tier via Google AI Studio) "
        "or OPENROUTER_API_KEY as an environment variable / GitHub Actions secret."
    )


def sanitize_markdown(markdown: str) -> str:
    """Clean common LLM markdown quirks: literal [brackets] around headings or hard-wrapped bold headlines."""
    text = markdown.replace("\r\n", "\n")
    # Join broken mid-headline wraps like "- **Nifty 2\n026] (date):**"
    text = re.sub(
        r"(^- \*\*[^\n*]+?)\n([^\n]+?\*\*:?\s*)$",
        lambda m: f"{m.group(1)}{'' if m.group(1)[-1].isdigit() and m.group(2)[0].isdigit() else ' '}{m.group(2)}",
        text,
        flags=re.MULTILINE,
    )
    # Strip literal [ ] wrapping item headlines: "- **[Title] (Ref):**" -> "- **Title (Ref):**"
    text = re.sub(
        r"^(-\s+\*\*)\[([^\]]+)\]([^*\n]*\*\*:?)",
        r"\1\2\3",
        text,
        flags=re.MULTILINE,
    )
    return text.strip()


def extract_spotlight_title(markdown: str) -> str:
    """Pull the Spotlight headline if present for archive selector convenience."""
    match = re.search(r"^##\s+Deep-Dive Spotlight:\s*(.+)$", markdown, flags=re.MULTILINE)
    return match.group(1).strip() if match else ""


def count_words(markdown: str) -> int:
    """Estimate readable word count excluding pure markdown table dividers/URLs."""
    text = re.sub(r"https?://\S+", "", markdown)
    text = re.sub(r"\|[-: ]+\|", " ", text)
    words = re.findall(r"[A-Za-z0-9₹$€£]+(?:[-'/.,][A-Za-z0-9]+)*", text)
    return len(words)


def load_existing_issues() -> list[dict[str, Any]]:
    """Load existing archive from data/issues.json if present."""
    if not ISSUES_JSON_PATH.exists():
        return []
    try:
        data = json.loads(ISSUES_JSON_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict) and item.get("date_key")]
    except Exception as exc:
        print(f"[WARN] Could not parse existing {ISSUES_JSON_PATH}: {exc}", file=sys.stderr)
    return []


def save_archive(issues: list[dict[str, Any]], now_ist: datetime) -> list[dict[str, Any]]:
    """Sort newest-first, prune beyond 60-day rolling window, and write JSON + JS files."""
    cutoff = (now_ist.date() - timedelta(days=MAX_ARCHIVE_DAYS - 1)).isoformat()

    by_date: dict[str, dict[str, Any]] = {}
    for issue in issues:
        key = str(issue.get("date_key", "")).strip()
        if not key or key < cutoff:
            continue
        by_date[key] = issue

    sorted_issues = sorted(by_date.values(), key=lambda x: str(x["date_key"]), reverse=True)
    if len(sorted_issues) > MAX_ARCHIVE_DAYS:
        sorted_issues = sorted_issues[:MAX_ARCHIVE_DAYS]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    json_text = json.dumps(sorted_issues, ensure_ascii=False, indent=2) + "\n"
    ISSUES_JSON_PATH.write_text(json_text, encoding="utf-8")

    js_text = (
        "// Auto-generated by generate_brief.py — do not edit manually.\n"
        f"window.CA_BRIEF_ISSUES = {json_text.rstrip()};\n"
    )
    ISSUES_JS_PATH.write_text(js_text, encoding="utf-8")
    return sorted_issues


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate the daily CA Daily Brief archive.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch RSS feeds and build the prompt without calling the AI API or writing files.",
    )
    parser.add_argument(
        "--keep-sample",
        action="store_true",
        help="Keep any existing sample preview entries instead of pruning them when real issues exist.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    now_ist = datetime.now(IST)
    date_key = now_ist.strftime("%Y-%m-%d")
    date_label = now_ist.strftime("%A, %d %B %Y")
    generated_at = now_ist.strftime("%d %b %Y, %I:%M %p IST")

    print(f"[INFO] Starting CA Daily Brief run for {date_key} ({generated_at})")
    market_pulse = fetch_market_pulse()
    feed_sections, rss_sources = fetch_rss_feeds()
    prompt = build_prompt(now_ist, feed_sections, market_pulse)

    if args.dry_run:
        print(
            f"[INFO] Dry run complete. Prompt length: {len(prompt):,} chars | "
            f"RSS links: {len(rss_sources)} | Market quotes: {len(market_pulse)}"
        )
        return 0

    provider, api_key, model = resolve_provider()
    print(f"[INFO] Calling provider={provider} model={model} with live web search...")

    if provider == "gemini":
        markdown, web_sources, resolved_model = call_gemini_api(prompt, api_key, model)
    else:
        markdown, web_sources, resolved_model = call_openrouter_api(prompt, api_key, model)

    markdown = sanitize_markdown(markdown)

    # Combine verified web grounding citations with official RSS + news RSS source links
    combined_sources = normalize_sources(web_sources + rss_sources[:35])
    word_count = count_words(markdown)

    new_issue: dict[str, Any] = {
        "date_key": date_key,
        "date_label": date_label,
        "generated_at": generated_at,
        "word_count": word_count,
        "model": resolved_model,
        "provider": provider,
        "is_sample": False,
        "spotlight_title": extract_spotlight_title(markdown),
        "market_pulse": market_pulse,
        "markdown": markdown,
        "sources": combined_sources,
    }

    existing = load_existing_issues()
    if not args.keep_sample:
        existing = [item for item in existing if not item.get("is_sample")]

    # Replace same date cleanly
    updated = [item for item in existing if item.get("date_key") != date_key]
    updated.append(new_issue)

    saved = save_archive(updated, now_ist)
    print(
        f"[INFO] Saved {date_key} ({word_count:,} words, {len(combined_sources)} sources). "
        f"Archive count: {len(saved)}."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
