#!/usr/bin/env python3
"""
ca-daily-brief pipeline — Daily Executive Edition.

Fetches:
- 8 live market benchmarks (Yahoo Finance public chart JSON, zero API key)
- 20 verified official, financial-press, tax, and Google News RSS feeds (parallel)

Generates a ~3,800–4,500 word (~18–22 min read) daily briefing in two focused
passes so all 7 pillars, Deep-Dive Spotlight, Quick Hits Radar, and Upcoming Calendar
receive calm, analytical depth with deterministic [S#] citations:
- Part A: At a Glance (7 rows), Deep-Dive Spotlight, Pillars 1–4
- Part B: Pillars 5–7, Quick Hits Radar (10–14 rapid items), Upcoming Calendar

Uses Google's direct Gemini API (GEMINI_API_KEY) by default (free-tier RSS-only;
google_search grounding opt-in via ENABLE_SEARCH_GROUNDING=true), with automatic
fallback to OpenRouter (OPENROUTER_API_KEY) if configured.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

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
THREADS_JSON_PATH = DATA_DIR / "threads.json"
LIBRARY_JSON_PATH = DATA_DIR / "library.json"

BUILD_DIR = ROOT_DIR / "build"
BUILD_CONTEXT_PATH = BUILD_DIR / "context.json"
BUILD_SYSTEM_PATH = BUILD_DIR / "system_instruction.md"
BUILD_PROMPT_A_PATH = BUILD_DIR / "prompt_a.md"
BUILD_PROMPT_B_PATH = BUILD_DIR / "prompt_b.md"
BUILD_PART_A_PATH = BUILD_DIR / "part_a.md"
BUILD_PART_B_PATH = BUILD_DIR / "part_b.md"
BUILD_FACTS_PATH = BUILD_DIR / "facts.json"
BUILD_WRITER_META_PATH = BUILD_DIR / "writer_meta.json"

MAX_ARCHIVE_DAYS = 60
MAX_THREADS_DAYS = 90
MAX_THREADS_STORED = 120
MAX_LIBRARY_DAYS = 180
MAX_LIBRARY_ENTRIES = 400
RSS_TIMEOUT_SECONDS = 15
RSS_MAX_WORKERS = 8
RSS_SUMMARY_MAX_CHARS = 1200
BODY_FETCH_TIMEOUT_SECONDS = 10
BODY_FETCH_MAX_WORKERS = 6
BODY_FETCH_PER_FEED = 5
BODY_MAX_CHARS = 2500
BODY_MAX_BYTES = 350_000
FIRECRAWL_API_URL = "https://api.firecrawl.dev/v2/scrape"
FIRECRAWL_MAX_PAGES = 10
FIRECRAWL_MAX_CHARS = 3200
FIRECRAWL_TIMEOUT_SECONDS = 45
EXA_API_URL = "https://api.exa.ai/search"
EXA_TIMEOUT_SECONDS = 20
EXA_NUM_RESULTS = 6
API_TIMEOUT_SECONDS = 150
MAX_API_RETRIES = 2
MAX_UNCITED_OTHER_SOURCES = 40

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_FREE_FALLBACK_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
]
DEFAULT_OPENROUTER_MODEL = "google/gemini-3.8-flash"

OPENROUTER_RESPONSES_URL = "https://openrouter.ai/api/v1/responses"
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

OFFICIAL_REGULATOR_DOMAINS = (
    "rbi.org.in",
    "sebi.gov.in",
    "federalreserve.gov",
)
BODY_FETCH_DOMAINS = OFFICIAL_REGULATOR_DOMAINS + ("taxguru.in",)
DIRECT_PRESS_DOMAINS = (
    "taxguru.in",
    "economictimes.indiatimes.com",
    "livemint.com",
)
BINARY_URL_SUFFIXES = (
    ".pdf", ".zip", ".rar", ".xls", ".xlsx", ".csv", ".doc", ".docx", ".ppt", ".pptx",
)
CHALLENGE_MARKERS = (
    "verify you are human",
    "cf-chl",
    "captcha",
    "access denied",
    "just a moment...",
    "enable javascript and cookies",
)
TRACKING_QUERY_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source",
}
DEDUP_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "in", "on", "to", "for", "by",
    "with", "as", "at", "from", "into", "over", "under", "after", "before",
    "amid", "about", "is", "are", "was", "were", "be", "been", "being", "has",
    "have", "had", "may", "might", "will", "would", "can", "could", "its",
    "their", "his", "her", "this", "that", "these", "those", "says", "said",
    "new", "more", "how", "why", "what", "when", "where", "who", "india",
    "indian", "heres", "here", "report", "news", "latest", "today",
}

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; CA-Daily-Brief/2.1; "
        "+https://github.com/sumitmunne12-cell/ca-daily-brief)"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
}
ARTICLE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; CA-Daily-Brief/2.1; "
        "+https://github.com/sumitmunne12-cell/ca-daily-brief)"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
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
    {"id": "indiavix", "label": "India VIX", "symbol": "^INDIAVIX", "prefix": "", "suffix": ""},
]

# group="A" feeds Part A (Pillars 1-4 + Spotlight + Glance); group="B" feeds Part B (Pillars 5-7 + Radar + Calendar)
RSS_FEEDS: list[dict[str, Any]] = [
    # Primary Official Regulatory Feeds
    {"name": "RBI Press Releases", "publisher": "RBI", "pillar": "official", "url": "https://rbi.org.in/pressreleases_rss.xml", "fallback_url": "https://news.google.com/rss/search?q=site:rbi.org.in/scripts/BS_PressReleaseDisplay+when:3d&hl=en-IN&gl=IN&ceid=IN:en", "region": "India", "group": "AB", "limit": 10},
    {"name": "RBI Notifications", "publisher": "RBI", "pillar": "official", "url": "https://rbi.org.in/notifications_rss.xml", "fallback_url": "https://news.google.com/rss/search?q=site:rbi.org.in/scripts/NotificationUser+when:5d&hl=en-IN&gl=IN&ceid=IN:en", "region": "India", "group": "AB", "limit": 10},
    {"name": "SEBI Circulars & Orders", "publisher": "SEBI", "pillar": "official", "url": "https://www.sebi.gov.in/sebirss.xml", "region": "India", "group": "AB", "limit": 12},
    {"name": "US Federal Reserve Press Releases", "publisher": "Federal Reserve", "pillar": "official", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "fallback_url": "https://news.google.com/rss/search?q=site:federalreserve.gov+press+release+when:7d&hl=en-US&gl=US&ceid=US:en", "region": "US", "group": "A", "limit": 10},
    # Premier Indian Tax & Financial Press Direct RSS
    {"name": "TaxGuru (Tax, GST, MCA, ITAT)", "publisher": "TaxGuru", "pillar": "direct_tax", "url": "https://taxguru.in/feed/", "region": "India", "group": "AB", "limit": 20},
    {"name": "Economic Times Economy", "publisher": "Economic Times", "pillar": "macro", "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms", "region": "India", "group": "A", "limit": 12},
    {"name": "Economic Times Markets", "publisher": "Economic Times", "pillar": "markets", "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "region": "India", "group": "A", "limit": 12},
    {"name": "Mint Economy", "publisher": "Mint", "pillar": "macro", "url": "https://www.livemint.com/rss/economy", "region": "India", "group": "A", "limit": 10},
    {"name": "Mint Markets", "publisher": "Mint", "pillar": "markets", "url": "https://www.livemint.com/rss/markets", "region": "India", "group": "A", "limit": 10},
    # Focused Topic Feeds (Google News RSS — zero API key)
    {
        "name": "News: Global Macro (Fed, ECB, China, Gold, Oil)",
        "pillar": "macro",
        "url": "https://news.google.com/rss/search?q=(Fed+OR+ECB+OR+BoJ+OR+%22US+Treasury%22+OR+Brent+OR+%22gold+price%22+OR+China+PMI)+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "A", "limit": 12,
    },
    {
        "name": "News: FII/DII, Bonds, IPOs & Deals (M&A/PE)",
        "pillar": "markets",
        "url": "https://news.google.com/rss/search?q=(%22FII%22+OR+%22DII%22+OR+IPO+OR+QIP+OR+%22M%26A%22+OR+%22private+equity%22)+India+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Direct Tax, CBDT, TDS & ITR",
        "pillar": "direct_tax",
        "url": "https://news.google.com/rss/search?q=(CBDT+OR+%22Income+Tax%22+OR+TDS+OR+ITR+OR+%22Form+26AS%22+OR+%22Section+43B%22)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Tax Litigation (ITAT, HC, SC, Transfer Pricing)",
        "pillar": "direct_tax",
        "url": "https://news.google.com/rss/search?q=(ITAT+OR+%22High+Court%22+OR+%22Supreme+Court%22)+(%22income+tax%22+OR+%22transfer+pricing%22+OR+DTAA+OR+GST)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Indirect Tax, GST, CBIC & GSTAT",
        "pillar": "indirect_tax",
        "url": "https://news.google.com/rss/search?q=(GST+OR+CBIC+OR+GSTAT+OR+GSTR+OR+%22input+tax+credit%22+OR+customs+OR+DGFT)+India+when:3d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "A", "limit": 12,
    },
    {
        "name": "News: Corporate Law, MCA, Companies Act & ICAI",
        "pillar": "corporate_law",
        "url": "https://news.google.com/rss/search?q=(MCA+OR+%22Companies+Act%22+OR+ICAI+OR+ROCs+OR+%22corporate+governance%22)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 12,
    },
    {
        "name": "News: IBC, IBBI, NCLT, NCLAT & Insolvency",
        "pillar": "corporate_law",
        "url": "https://news.google.com/rss/search?q=(IBC+OR+IBBI+OR+NCLT+OR+NCLAT+OR+CIRP+OR+insolvency)+India+when:5d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 10,
    },
    {
        "name": "News: FEMA, ODI, LRS, ECB & Cross-Border",
        "pillar": "corporate_law",
        "url": "https://news.google.com/rss/search?q=(FEMA+OR+ECB+OR+LRS+OR+ODI+OR+%22Enforcement+Directorate%22)+RBI+India+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 10,
    },
    {
        "name": "News: Ind AS, NFRA, Audit Standards & CARO",
        "pillar": "accounting",
        "url": "https://news.google.com/rss/search?q=(%22Ind+AS%22+OR+NFRA+OR+CARO+OR+%22statutory+audit%22+OR+%22internal+audit%22)+India+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "India", "group": "B", "limit": 12,
    },
    {
        "name": "News: IFRS, IASB, FASB US GAAP, PCAOB & BRSR/ESG",
        "pillar": "accounting",
        "url": "https://news.google.com/rss/search?q=(IFRS+OR+IASB+OR+FASB+OR+PCAOB+OR+BRSR+OR+%22sustainability+disclosure%22)+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "B", "limit": 12,
    },
    {
        "name": "News: Real Estate, REITs, GCC Office, RERA & US CRE",
        "pillar": "real_estate",
        "url": "https://news.google.com/rss/search?q=(REIT+OR+RERA+OR+%22GCC%22+office+OR+%22data+centre%22+OR+multifamily+OR+%22commercial+real+estate%22)+when:4d&hl=en-IN&gl=IN&ceid=IN:en",
        "region": "Global", "group": "B", "limit": 12,
    },
]

SYSTEM_INSTRUCTION = """You are a senior macro strategist, markets editor, and financial analyst authoring "Daily Brief" — a rigorous, calm, institutional-grade morning intelligence briefing covering Indian & global macroeconomics, markets, deals, tax & litigation, corporate & securities regulation, accounting standards, and real estate.

AUDIENCE & TONE:
- Write for a sharp, finance-literate / CA-qualified reader following markets, policy, law, and financial reporting — NOT a practicing audit partner chasing client filings.
- Do NOT write "advise your clients", "client check", "CA Actionable", "audit committee briefing", or practice-management checklists. Focus purely on clear facts, underlying mechanics, earnings/valuation/tax implications, and second-order effects.

NON-NEGOTIABLE ACCURACY & CITATION STANDARDS:
1. Verify every figure, percentage, bps move, yield, FX rate, index close, circular/notification reference, case citation, prior comparison, and effective date strictly against the Verified Live Market Snapshot, feed snippets/body text, and web search (when enabled).
2. Quote Indian banking, fiscal, and macro totals in the EXACT unit printed in the source (do NOT mentally convert crore to lakh crore or INR to USD unless computed explicitly from the live USD/INR snapshot).
3. NEVER fabricate circular numbers, case names, ITAT/HC/GSTAT rulings, bps spreads, yields, percentages, dates, prior comparisons, URLs, or financial figures absent from the snippet/fetched text or live market snapshot. Write "details in full release" instead — never guess from memory.
4. Each feed entry is tagged with a short source ID such as [S1], [S2]. Cite [S#] directly beside every analytical item's reference, Spotlight factual claim, Quick Hits Radar bullet, and sourced Calendar row — use AT MOST 1 citation per claim (do not repeat the same [S#] twice in one sentence or emit duplicate publishers back-to-back). Do NOT wrap [S#] in backticks, do NOT copy or invent raw URLs, and do NOT invent tags like [Snapshot] (write "Market Snapshot" without brackets for live market quotes).
5. Standardize every reference format as DD Mon YYYY · [S#] (for example 31 Dec 2026 · [S4]).
6. Keep every pillar headline on ONE single line with NO square brackets [ ] around the headline itself (square brackets are strictly for [S#] source IDs).
7. Plain prose and Markdown tables ONLY — NEVER output fenced code blocks, triple backticks, or ASCII boxes/charts/diagrams.
8. Output ONLY clean Markdown using the EXACT section headings requested — no preamble, no meta-commentary, no trailing chat."""


def env_flag(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"<!--.*?-->", " ", raw, flags=re.DOTALL)
    cleaned = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def truncate_words(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (cut or text[: max_chars - 1].rstrip()) + "…"


def host_matches(url: str, domains: tuple[str, ...]) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return False
    return any(host == d or host.endswith("." + d) for d in domains)


def is_google_news_url(url: str) -> bool:
    return host_matches(url, ("news.google.com",))


PUBLISHER_ALIASES = {
    "the economic times": "Economic Times",
    "cfo.economictimes.indiatimes.com": "ET CFO",
    "economictimes.indiatimes.com": "Economic Times",
    "the times of india": "Times of India",
    "livemint.com": "Mint",
    "www.livemint.com": "Mint",
}


def clean_publisher_label(raw: str, url: str = "") -> str:
    label = re.sub(r"\s+", " ", strip_html(raw)).strip()
    label = label.replace("[", "(").replace("]", ")")
    if label:
        return PUBLISHER_ALIASES.get(label.lower(), label)
    if url:
        try:
            host = (urlparse(url).hostname or "").lower().removeprefix("www.") or "Source"
            return PUBLISHER_ALIASES.get(host, host)
        except Exception:
            pass
    return "Source"


def extract_entry_summary(entry: Any) -> str:
    candidates: list[str] = []
    content_list = entry.get("content")
    if isinstance(content_list, list):
        for block in content_list:
            if isinstance(block, dict) and block.get("value"):
                candidates.append(strip_html(str(block["value"])))
    for field in ("description", "summary"):
        val = entry.get(field)
        if val:
            candidates.append(strip_html(str(val)))
    detail = entry.get("summary_detail")
    if isinstance(detail, dict) and detail.get("value"):
        candidates.append(strip_html(str(detail["value"])))
    best = max((c for c in candidates if c), key=len, default="")
    return truncate_words(best, RSS_SUMMARY_MAX_CHARS)


def extract_entry_publisher(entry: Any, feed: dict[str, Any], raw_title: str) -> tuple[str, str]:
    """Return (clean_title, publisher), capturing entry.source.title for Google News feeds."""
    is_gnews = is_google_news_url(feed.get("url", "")) or is_google_news_url(str(entry.get("link", "")))
    src_title = ""
    source_obj = entry.get("source")
    if isinstance(source_obj, dict):
        src_title = str(source_obj.get("title") or "").strip()
    elif source_obj is not None:
        src_title = str(getattr(source_obj, "title", "") or "").strip()

    publisher = clean_publisher_label(src_title, str(entry.get("link", ""))) if src_title else ""
    title = raw_title.strip()

    if is_gnews:
        if not publisher and " - " in title:
            maybe_title, maybe_pub = title.rsplit(" - ", 1)
            if maybe_title.strip() and 2 <= len(maybe_pub.strip()) <= 64:
                title = maybe_title.strip()
                publisher = clean_publisher_label(maybe_pub)
        elif publisher and title.endswith(f" - {publisher}"):
            trimmed = title[: -(len(publisher) + 3)].strip()
            if trimmed:
                title = trimmed
        if not publisher:
            publisher = clean_publisher_label(feed.get("publisher") or feed["name"])
    else:
        publisher = clean_publisher_label(feed.get("publisher") or publisher or feed["name"], str(entry.get("link", "")))

    return title, publisher


def format_entry_date(entry: Any) -> str:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc).astimezone(IST)
            return dt.strftime("%d %b %Y")
        except Exception:
            pass
    raw = str(entry.get("published") or entry.get("updated") or "").strip()
    if raw:
        m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})\w*\s+(\d{4})", raw)
        if m:
            return f"{int(m.group(1)):02d} {m.group(2).title()} {m.group(3)}"
        return raw[:24]
    return "Recent"


def entry_sort_ts(entry: Any) -> float:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            return datetime(*parsed[:6], tzinfo=timezone.utc).timestamp()
        except Exception:
            pass
    return 0.0


class _ArticleParagraphExtractor(HTMLParser):
    """Lightweight stdlib HTML paragraph extractor preferring <article>/<main>."""

    SKIP_TAGS = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg"}
    FOCUS_TAGS = {"article", "main"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._focus_depth = 0
        self._in_p = False
        self._buf: list[str] = []
        self.focus_paragraphs: list[str] = []
        self.all_paragraphs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if t in self.FOCUS_TAGS:
            self._focus_depth += 1
        elif t == "p" and self._skip_depth == 0:
            self._in_p = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t in self.FOCUS_TAGS and self._focus_depth > 0:
            self._focus_depth -= 1
        elif t == "p" and self._in_p:
            self._in_p = False
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if len(text) >= 40:
                self.all_paragraphs.append(text)
                if self._focus_depth > 0:
                    self.focus_paragraphs.append(text)
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_p and self._skip_depth == 0:
            self._buf.append(data)

    def extract(self) -> str:
        chosen = self.focus_paragraphs if len(" ".join(self.focus_paragraphs)) >= 180 else self.all_paragraphs
        seen: set[str] = set()
        out: list[str] = []
        for para in chosen:
            low = para.lower()
            if low in seen:
                continue
            if any(noise in low for noise in ("all rights reserved", "copyright ©", "cookie policy", "subscribe to our")):
                continue
            seen.add(low)
            out.append(para)
        return truncate_words(" ".join(out), BODY_MAX_CHARS)


def fetch_article_body(url: str) -> str:
    """Best-effort paragraph fetch for public non-paywalled direct feeds only."""
    if not url.startswith(("http://", "https://")) or not host_matches(url, BODY_FETCH_DOMAINS):
        return ""
    path_lower = urlparse(url).path.lower()
    if path_lower.endswith(BINARY_URL_SUFFIXES):
        return ""
    try:
        with requests.get(url, headers=ARTICLE_HEADERS, timeout=BODY_FETCH_TIMEOUT_SECONDS, stream=True) as resp:
            if resp.status_code != 200:
                return ""
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if ctype and "html" not in ctype and "xml" not in ctype:
                return ""
            raw_chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_content(chunk_size=16_384):
                if not chunk:
                    continue
                raw_chunks.append(chunk)
                total += len(chunk)
                if total >= BODY_MAX_BYTES:
                    break
            raw_bytes = b"".join(raw_chunks)
            encoding = resp.encoding or "utf-8"
            page_html = raw_bytes.decode(encoding, errors="replace")
        low = page_html[:20000].lower()
        if any(marker in low for marker in CHALLENGE_MARKERS):
            return ""
        parser = _ArticleParagraphExtractor()
        parser.feed(page_html)
        parser.close()
        extracted = parser.extract()
        if not extracted:
            return ""
        # Skip flattened multi-column numeric tables (e.g., RBI statistical position sheets)
        # where stripping tags loses column headers and risks 10x unit misreads.
        digit_ratio = sum(ch.isdigit() for ch in extracted) / max(1, len(extracted))
        if digit_ratio >= 0.22:
            return ""
        return extracted
    except Exception:
        return ""


def fetch_via_firecrawl(url: str, api_key: str) -> str:
    """Scrape HTML/tables/PDFs into clean header-preserving Markdown via Firecrawl free tier."""
    if not api_key or not url.startswith(("http://", "https://")):
        return ""
    try:
        resp = requests.post(
            FIRECRAWL_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={"url": url, "formats": ["markdown"], "onlyMainContent": True},
            timeout=FIRECRAWL_TIMEOUT_SECONDS,
        )
        if resp.status_code != 200:
            print(
                f"[WARN] Firecrawl HTTP {resp.status_code} for {url}: {resp.text[:180]}",
                file=sys.stderr,
            )
            return ""
        data = resp.json()
        if not data.get("success"):
            print(
                f"[WARN] Firecrawl failed for {url}: {str(data.get('error') or data)[:180]}",
                file=sys.stderr,
            )
            return ""
        md = str((data.get("data") or {}).get("markdown") or "").strip()
        if not md:
            print(f"[WARN] Firecrawl returned empty markdown for {url}", file=sys.stderr)
            return ""
        # Drop boilerplate navigation lines while preserving Markdown tables and headings.
        md = re.sub(r"\n{3,}", "\n\n", md).strip()
        return truncate_words(md, FIRECRAWL_MAX_CHARS)
    except Exception as exc:
        print(f"[WARN] Firecrawl error for {url}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return ""


EXA_QUERIES: list[dict[str, str]] = [
    {
        "name": "Exa: Global Central Banks, Yields & Macro",
        "query": "Federal Reserve press release OR ECB OR BoJ OR US Treasury yield OR Brent crude macro update",
        "region": "Global",
        "pillar": "macro",
        "group": "A",
    },
    {
        "name": "Exa: India Markets, IPOs, QIPs & M&A Deals",
        "query": "India IPO QIP FII DII corporate bond M&A private equity deal",
        "region": "India",
        "pillar": "markets",
        "group": "A",
    },
    {
        "name": "Exa: India Tax Rulings (SC, HC, ITAT, GSTAT, GST)",
        "query": "India income tax CBDT Supreme Court High Court ITAT GSTAT GST circular ruling",
        "region": "India",
        "pillar": "direct_tax",
        "group": "A",
    },
    {
        "name": "Exa: India Corporate Law, SEBI, IBC, NCLT & FEMA",
        "query": "SEBI circular RBI FEMA MCA Companies Act IBC IBBI NCLT NCLAT India",
        "region": "India",
        "pillar": "corporate_law",
        "group": "B",
    },
    {
        "name": "Exa: Accounting Standards, Audit, ESG & Real Estate",
        "query": "Ind AS NFRA ICAI IFRS IASB FASB PCAOB BRSR OR India REIT GCC office real estate",
        "region": "Global",
        "pillar": "accounting",
        "group": "B",
    },
]


def fetch_exa_sections(api_key: str, now_ist: datetime) -> tuple[list[dict[str, Any]], int, int]:
    """Optional Exa semantic discovery returning direct publisher URLs + highlights."""
    if not api_key:
        return [], 0, 0
    lookback_days = 4 if now_ist.weekday() in (0, 5, 6) else 2
    start_date = (now_ist.date() - timedelta(days=lookback_days)).isoformat()
    headers = {"x-api-key": api_key, "Content-Type": "application/json"}
    sections: list[dict[str, Any]] = []
    ok_queries = 0
    total_items = 0

    for spec in EXA_QUERIES:
        items: list[dict[str, Any]] = []
        error_msg = ""
        try:
            resp = requests.post(
                EXA_API_URL,
                headers=headers,
                json={
                    "query": spec["query"],
                    "type": "auto",
                    "numResults": EXA_NUM_RESULTS,
                    "startPublishedDate": f"{start_date}T00:00:00.000Z",
                    "contents": {"highlights": True},
                },
                timeout=EXA_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
            ok_queries += 1
            for entry_idx, r in enumerate(results):
                url = str(r.get("url") or "").strip()
                title = strip_html(str(r.get("title") or ""))
                if not url.startswith(("http://", "https://")) or not title:
                    continue
                highlights = r.get("highlights") or []
                snippet = truncate_words(
                    strip_html(" ".join(str(h) for h in highlights if h)),
                    RSS_SUMMARY_MAX_CHARS,
                )
                pub_raw = str(r.get("publishedDate") or "").strip()
                pub_label = "Recent"
                sort_ts = 0.0
                if pub_raw:
                    try:
                        dt = datetime.fromisoformat(pub_raw.replace("Z", "+00:00")).astimezone(IST)
                        pub_label = dt.strftime("%d %b %Y")
                        sort_ts = dt.timestamp()
                    except Exception:
                        pub_label = pub_raw[:10]
                publisher = clean_publisher_label("", url)
                items.append(
                    {
                        "feed_idx": 100 + len(sections),
                        "entry_idx": entry_idx,
                        "feed_name": spec["name"],
                        "feed_names": {spec["name"]},
                        "region": spec["region"],
                        "pillar": spec["pillar"],
                        "groups": spec["group"],
                        "publisher": publisher,
                        "title": title,
                        "published": pub_label,
                        "sort_ts": sort_ts,
                        "link": url,
                        "summary": snippet,
                        "is_official": host_matches(url, OFFICIAL_REGULATOR_DOMAINS),
                    }
                )
        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            print(f"[WARN] {spec['name']} failed: {error_msg}", file=sys.stderr)
        total_items += len(items)
        print(f"[INFO] {spec['name']}: {len(items)} items" + (" (err)" if error_msg else ""))
        sections.append({**spec, "url": EXA_API_URL, "items": items, "error": error_msg})

    return sections, ok_queries, total_items


def canonicalize_url(url: str) -> str:
    u = (url or "").strip()
    if not u.startswith(("http://", "https://")):
        return ""
    try:
        parsed = urlparse(u)
        scheme = parsed.scheme.lower()
        netloc = (parsed.netloc or "").lower().removeprefix("www.")
        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        if len(path) > 1:
            path = path.rstrip("/")
        filtered_q = [
            (k, v)
            for k, v in parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in TRACKING_QUERY_PARAMS
        ]
        query = urlencode(sorted(filtered_q))
        return urlunparse((scheme, netloc, path, "", query, ""))
    except Exception:
        return u


def title_tokens(title: str) -> set[str]:
    clean = re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())
    return {tok for tok in clean.split() if len(tok) >= 2 and tok not in DEDUP_STOPWORDS}


def is_duplicate_story(a: dict[str, Any], b: dict[str, Any]) -> bool:
    if a["canonical_url"] and a["canonical_url"] == b["canonical_url"]:
        return True
    ta_norm = re.sub(r"[^a-z0-9]+", " ", a["title"].lower()).strip()
    tb_norm = re.sub(r"[^a-z0-9]+", " ", b["title"].lower()).strip()
    if ta_norm and ta_norm == tb_norm:
        return True
    toks_a, toks_b = a["tokens"], b["tokens"]
    if not toks_a or not toks_b:
        return False
    min_len = min(len(toks_a), len(toks_b))
    overlap = len(toks_a & toks_b)
    if min_len >= 4:
        jaccard = overlap / len(toks_a | toks_b)
        if jaccard >= 0.65:
            return True
    if min_len >= 5 and (overlap / min_len) >= 0.85 and abs(len(toks_a) - len(toks_b)) <= 3:
        return True
    return False


def source_priority(item: dict[str, Any]) -> int:
    url = item.get("link", "")
    if host_matches(url, OFFICIAL_REGULATOR_DOMAINS):
        return 3
    if host_matches(url, DIRECT_PRESS_DOMAINS):
        return 2
    if is_google_news_url(url):
        return 0
    return 1


def dedup_feed_items(raw_items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate overlapping stories across feeds before assigning [S#] IDs."""
    # Sort so official/direct feeds win duplicate ties before Google News redirects.
    ordered = sorted(
        raw_items,
        key=lambda x: (-source_priority(x), -len(x.get("summary", "")), -float(x.get("sort_ts", 0.0))),
    )
    kept: list[dict[str, Any]] = []
    removed = 0

    for item in ordered:
        candidate = {
            **item,
            "canonical_url": canonicalize_url(item.get("link", "")),
            "tokens": title_tokens(item.get("title", "")),
        }
        matched = next((existing for existing in kept if is_duplicate_story(existing, candidate)), None)
        if matched is not None:
            removed += 1
            matched["groups"] = "".join(sorted(set(matched["groups"] + candidate["groups"])))
            matched["feed_names"].update(candidate["feed_names"])
            if len(candidate.get("summary", "")) > len(matched.get("summary", "")):
                matched["summary"] = candidate["summary"]
            if candidate.get("sort_ts", 0.0) > matched.get("sort_ts", 0.0) and candidate.get("published") != "Recent":
                matched["published"] = candidate["published"]
                matched["sort_ts"] = candidate["sort_ts"]
            continue
        kept.append(candidate)

    # Restore feed order so official releases appear first, then press, then topic feeds.
    kept.sort(key=lambda x: (int(x.get("feed_idx", 999)), int(x.get("entry_idx", 999))))
    for item in kept:
        item.pop("canonical_url", None)
        item.pop("tokens", None)
    return kept, removed


def _safe_zoneinfo(tz_name: str | None) -> Any:
    if tz_name:
        try:
            from zoneinfo import ZoneInfo

            return ZoneInfo(tz_name)
        except Exception:
            pass
    return IST


def _valid_positive_float(val: Any) -> float | None:
    try:
        num = float(val)
        if num > 0 and num == num:
            return num
    except (TypeError, ValueError):
        pass
    return None


def parse_yahoo_chart_payload(payload: dict[str, Any], item: dict[str, str]) -> dict[str, Any] | None:
    """Parse Yahoo Finance chart JSON, deduplicating same-day/stale trailing bars."""
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not result:
        return None
    meta = result.get("meta") or {}
    tz = _safe_zoneinfo(meta.get("exchangeTimezoneName"))
    timestamps = result.get("timestamp") or []
    closes_raw = (((result.get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []

    by_date: dict[str, tuple[int, float]] = {}
    for ts, close in zip(timestamps, closes_raw):
        if ts is None or close is None:
            continue
        try:
            ts_int = int(ts)
            c_val = float(close)
        except (TypeError, ValueError):
            continue
        if c_val != c_val:
            continue
        date_key = datetime.fromtimestamp(ts_int, tz=timezone.utc).astimezone(tz).strftime("%Y-%m-%d")
        # Keep the latest bar per trading day so duplicate intraday/close bars collapse cleanly.
        if date_key not in by_date or ts_int >= by_date[date_key][0]:
            by_date[date_key] = (ts_int, c_val)

    dedup_bars = [(d, by_date[d][0], by_date[d][1]) for d in sorted(by_date.keys())]
    if not dedup_bars:
        return None

    reg_price = _valid_positive_float(meta.get("regularMarketPrice"))
    price_raw = reg_price if reg_price is not None else dedup_bars[-1][2]

    reg_time_raw = meta.get("regularMarketTime")
    try:
        quote_ts = int(reg_time_raw) if reg_time_raw is not None else dedup_bars[-1][1]
    except (TypeError, ValueError):
        quote_ts = dedup_bars[-1][1]

    quote_date = datetime.fromtimestamp(quote_ts, tz=timezone.utc).astimezone(tz).strftime("%Y-%m-%d")
    as_of_ist = datetime.fromtimestamp(quote_ts, tz=timezone.utc).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

    # Prefer explicit previous-close metadata; only trust chartPreviousClose for range=1d
    # (on range=10d, chartPreviousClose is the close from 10 days earlier, not yesterday).
    prev_raw = (
        _valid_positive_float(meta.get("regularMarketPreviousClose"))
        or _valid_positive_float(meta.get("previousClose"))
        or (_valid_positive_float(meta.get("chartPreviousClose")) if str(meta.get("range", "")) == "1d" else None)
    )
    if prev_raw is None:
        prior_bars = [b for b in dedup_bars if b[0] < quote_date]
        if prior_bars:
            prev_raw = prior_bars[-1][2]
        elif len(dedup_bars) >= 2:
            prev_raw = dedup_bars[-2][2]
        else:
            prev_raw = price_raw

    chg_raw = price_raw - prev_raw
    chg_pct = round((chg_raw / prev_raw) * 100, 2) if prev_raw else 0.0

    window_vals = [b[2] for b in dedup_bars[-7:]] + [price_raw]
    regime_vals = [b[2] for b in dedup_bars[-30:]] + [price_raw]
    avg_30d = round(sum(regime_vals) / len(regime_vals), 2) if regime_vals else round(price_raw, 2)
    pct_rank_30d = (
        round((sum(1 for v in regime_vals if v <= price_raw) / len(regime_vals)) * 100)
        if len(regime_vals) >= 5
        else None
    )

    is_yield = item.get("suffix") == "%"
    chg_5d_pct: float | None = None
    chg_30d_pct: float | None = None
    chg_5d_bps: int | None = None
    chg_30d_bps: int | None = None
    prior_bars_all = [b for b in dedup_bars if b[0] < quote_date] or dedup_bars[:-1]
    if len(prior_bars_all) >= 5:
        ref_5d = prior_bars_all[-5][2]
        if ref_5d:
            chg_5d_pct = round(((price_raw - ref_5d) / ref_5d) * 100, 2)
            if is_yield:
                chg_5d_bps = round((price_raw - ref_5d) * 100)
    if len(prior_bars_all) >= 12:
        ref_30d = prior_bars_all[0][2]
        if ref_30d:
            chg_30d_pct = round(((price_raw - ref_30d) / ref_30d) * 100, 2)
            if is_yield:
                chg_30d_bps = round((price_raw - ref_30d) * 100)

    return {
        "id": item["id"],
        "label": item["label"],
        "symbol": item["symbol"],
        "price": round(price_raw, 2),
        "change": round(chg_raw, 2),
        "change_pct": chg_pct,
        "prefix": item["prefix"],
        "suffix": item["suffix"],
        "range_low": round(min(window_vals), 2),
        "range_high": round(max(window_vals), 2),
        "avg_30d": avg_30d,
        "pct_rank_30d": pct_rank_30d,
        "chg_5d_pct": chg_5d_pct,
        "chg_30d_pct": chg_30d_pct,
        "chg_5d_bps": chg_5d_bps,
        "chg_30d_bps": chg_30d_bps,
        "as_of": as_of_ist,
        "as_of_ts": quote_ts,
    }


def fetch_market_pulse() -> tuple[list[dict[str, Any]], str]:
    pulse: list[dict[str, Any]] = []
    latest_ts = 0
    headers = {"User-Agent": "Mozilla/5.0 (compatible; CA-Daily-Brief/2.1)"}

    for item in MARKET_SYMBOLS:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{item['symbol']}?range=1mo&interval=1d"
        try:
            resp = requests.get(url, headers=headers, timeout=12)
            resp.raise_for_status()
            parsed = parse_yahoo_chart_payload(resp.json(), item)
            if not parsed:
                continue
            latest_ts = max(latest_ts, int(parsed.pop("as_of_ts", 0)))
            pulse.append(parsed)
            print(
                f"[INFO] Market pulse {item['label']}: {parsed['price']} "
                f"({parsed['change_pct']:+.2f}%) as of {parsed['as_of']}"
            )
        except Exception as exc:
            print(f"[WARN] Market pulse failed for {item['label']}: {exc}", file=sys.stderr)

    market_as_of = (
        datetime.fromtimestamp(latest_ts, tz=timezone.utc).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
        if latest_ts
        else ""
    )
    in10y = fetch_india_10y_gsec()
    if in10y:
        pulse.append(in10y)
        print(
            f"[INFO] Market pulse {in10y['label']}: {in10y['price']}% "
            f"({in10y['change']:+.2f} pp / 30d: {in10y.get('chg_30d_bps')} bps)"
        )
    return pulse, market_as_of


def parse_te_india10y_html(page_html: str) -> dict[str, Any] | None:
    """Parse India 10Y G-Sec yield & daily/monthly change from TradingEconomics metaDesc."""
    m_desc = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', page_html, re.IGNORECASE)
    if not m_desc:
        return None
    desc = html.unescape(m_desc.group(1))
    m_y = re.search(r"India\s+10Y[^0-9]{0,40}(rose|fell|remained|stood|edged|dropped|climbed|was|at|to)\s+(?:to\s+)?(\d+\.\d+)%", desc, re.IGNORECASE)
    if not m_y:
        m_y = re.search(r"(\d+\.\d+)%", desc)
        if not m_y:
            return None
        verb, price_raw = "", float(m_y.group(1))
    else:
        verb, price_raw = m_y.group(1).lower(), float(m_y.group(2))

    chg_raw = 0.0
    m_d = re.search(r"(\d+\.\d+)\s+percentage points?\s+(increase|decrease|rise|fall|drop|gain)", desc, re.IGNORECASE)
    if m_d:
        mag = float(m_d.group(1))
        direction = m_d.group(2).lower()
        chg_raw = mag if direction in ("increase", "rise", "gain") else -mag
    elif verb in ("fell", "dropped"):
        chg_raw = -0.0

    prev_raw = price_raw - chg_raw if (price_raw - chg_raw) > 0 else price_raw
    chg_pct = round((chg_raw / prev_raw) * 100, 2) if prev_raw else 0.0

    chg_30d_bps: int | None = None
    chg_30d_pct: float | None = None
    m_30 = re.search(r"past month[^.]{0,60}?(risen|fallen|increased|decreased|up|down)\s+(?:by\s+)?(\d+\.\d+)\s+(?:percentage )?points?", desc, re.IGNORECASE)
    if m_30:
        sign = 1 if m_30.group(1).lower() in ("risen", "increased", "up") else -1
        delta_pp = sign * float(m_30.group(2))
        chg_30d_bps = round(delta_pp * 100)
        ref_30 = price_raw - delta_pp
        if ref_30 > 0:
            chg_30d_pct = round((delta_pp / ref_30) * 100, 2)

    as_of = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    m_dt = re.search(r"on\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})", desc)
    if m_dt:
        try:
            as_of = datetime.strptime(m_dt.group(1), "%B %d, %Y").strftime("%d %b %Y")
        except ValueError:
            pass

    return {
        "id": "in10y",
        "label": "India 10Y G-Sec",
        "symbol": "IN10Y",
        "price": round(price_raw, 2),
        "change": round(chg_raw, 2),
        "change_pct": chg_pct,
        "prefix": "",
        "suffix": "%",
        "range_low": round(min(price_raw, prev_raw), 2),
        "range_high": round(max(price_raw, prev_raw), 2),
        "avg_30d": None,
        "pct_rank_30d": None,
        "chg_5d_pct": None,
        "chg_30d_pct": chg_30d_pct,
        "chg_5d_bps": None,
        "chg_30d_bps": chg_30d_bps,
        "as_of": as_of,
    }


def fetch_india_10y_gsec() -> dict[str, Any] | None:
    """Best-effort India 10Y benchmark G-Sec yield from TradingEconomics public page."""
    try:
        resp = requests.get(
            "https://tradingeconomics.com/india/government-bond-yield",
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            },
            timeout=10,
        )
        if resp.status_code != 200:
            print(f"[INFO] India 10Y G-Sec unavailable (HTTP {resp.status_code}); skipping.", file=sys.stderr)
            return None
        return parse_te_india10y_html(resp.text)
    except Exception as exc:
        print(f"[INFO] India 10Y G-Sec skipped ({type(exc).__name__}); continuing.", file=sys.stderr)
        return None


def fetch_india_flows() -> list[dict[str, Any]]:
    """Best-effort NSE FII/DII daily cash-market flows (₹ crore); returns [] on block/error."""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/reports/fii-dii",
        }
    )
    try:
        session.get("https://www.nseindia.com/", timeout=8)
        resp = session.get("https://www.nseindia.com/api/fiidiiTradeReact", timeout=10)
        if resp.status_code != 200:
            print(f"[INFO] NSE FII/DII unavailable (HTTP {resp.status_code}); continuing without flows.", file=sys.stderr)
            return []
        rows = resp.json()
        if not isinstance(rows, list):
            return []
        cleaned: list[dict[str, Any]] = []
        for row in rows:
            cat = str(row.get("category") or "").strip()
            dt = str(row.get("date") or "").strip()
            try:
                buy = round(float(str(row.get("buyValue") or "0").replace(",", "")), 2)
                sell = round(float(str(row.get("sellValue") or "0").replace(",", "")), 2)
                net = round(float(str(row.get("netValue") or "0").replace(",", "")), 2)
            except ValueError:
                continue
            if cat:
                cleaned.append({"category": cat, "date": dt, "buy_cr": buy, "sell_cr": sell, "net_cr": net})
        if cleaned:
            summary = ", ".join(f"{r['category']} {r['net_cr']:+,.2f} Cr" for r in cleaned)
            print(f"[INFO] NSE FII/DII flows ({cleaned[0]['date']}): {summary}")
        return cleaned
    except Exception as exc:
        print(f"[INFO] NSE FII/DII skipped ({type(exc).__name__}); continuing without flows.", file=sys.stderr)
        return []


def load_recent_headlines(current_date_key: str, days: int = 3, limit: int = 30) -> list[str]:
    """Load recent pillar/Spotlight headlines from prior archived issues to prevent multi-day repeats."""
    if not ISSUES_DIR.exists():
        return []
    files = sorted(
        (p for p in ISSUES_DIR.glob("*.json") if p.stem < current_date_key),
        key=lambda p: p.stem,
        reverse=True,
    )[:days]
    recent: list[str] = []
    seen: set[str] = set()
    for p in files:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        dt_key = str(data.get("date_key") or p.stem)
        spot = str(data.get("spotlight_title") or "").strip()
        if spot and spot.lower() not in seen:
            seen.add(spot.lower())
            recent.append(f"[{dt_key} Spotlight] {spot}")
        md = str(data.get("markdown") or "")
        cur_sec = ""
        for line in md.splitlines():
            if line.startswith("## "):
                cur_sec = line
            elif line.startswith("- **") and re.match(r"^## [1-7]\.", cur_sec):
                raw_h = re.sub(r"\([^)]*\]\(https?://[^)]+\)[^)]*\)", "", line[2:])
                raw_h = re.sub(r"\*\*", "", raw_h).strip().rstrip(":").strip()
                raw_h = re.sub(r"\s+", " ", raw_h)
                if raw_h and len(raw_h) >= 12 and raw_h.lower() not in seen:
                    seen.add(raw_h.lower())
                    recent.append(f"[{dt_key}] {raw_h}")
                if len(recent) >= limit:
                    return recent
    return recent


_GNEWS_SEM = threading.Semaphore(2)


def _fetch_single_feed(feed_idx: int, feed: dict[str, Any]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    error_msg = ""
    limit = int(feed.get("limit", 12))
    urls_to_try = [feed["url"]]
    if feed.get("fallback_url"):
        urls_to_try.append(str(feed["fallback_url"]))

    last_exc: Exception | None = None
    for candidate_url in urls_to_try:
        is_gnews = is_google_news_url(candidate_url)
        try:
            resp = None
            for attempt in range(2):
                if is_gnews:
                    with _GNEWS_SEM:
                        time.sleep(0.25 if attempt == 0 else 2.0)
                        resp = requests.get(candidate_url, headers=HTTP_HEADERS, timeout=RSS_TIMEOUT_SECONDS)
                else:
                    resp = requests.get(candidate_url, headers=HTTP_HEADERS, timeout=RSS_TIMEOUT_SECONDS)
                if resp.status_code == 429 and attempt == 0:
                    continue
                break
            assert resp is not None
            resp.raise_for_status()
            parsed = feedparser.parse(resp.content)
            effective_feed = {**feed, "url": candidate_url}
            for entry_idx, entry in enumerate(parsed.entries[:limit]):
                raw_title = strip_html(str(entry.get("title", "")))
                if not raw_title:
                    continue
                title, publisher = extract_entry_publisher(entry, effective_feed, raw_title)
                link = str(entry.get("link", "")).strip()
                summary = extract_entry_summary(entry)
                items.append(
                    {
                        "feed_idx": feed_idx,
                        "entry_idx": entry_idx,
                        "feed_name": feed["name"],
                        "feed_names": {feed["name"]},
                        "region": feed["region"],
                        "pillar": feed.get("pillar", ""),
                        "groups": str(feed.get("group", "AB")),
                        "publisher": publisher,
                        "title": title,
                        "published": format_entry_date(entry),
                        "sort_ts": entry_sort_ts(entry),
                        "link": link,
                        "summary": summary,
                        "is_official": host_matches(link, OFFICIAL_REGULATOR_DOMAINS) or feed.get("pillar") == "official",
                    }
                )
            if items or candidate_url == urls_to_try[-1]:
                last_exc = None
                break
        except Exception as exc:
            last_exc = exc
            if candidate_url != urls_to_try[-1]:
                print(
                    f"[INFO] {feed['name']} primary failed ({type(exc).__name__}); trying fallback feed...",
                    file=sys.stderr,
                )
                continue
    if last_exc is not None and not items:
        error_msg = f"{type(last_exc).__name__}: {last_exc}"
    return {
        "feed_idx": feed_idx,
        "feed": feed,
        "items": items,
        "error": error_msg,
    }


def fetch_rss_feeds(
    now_ist: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any]]:
    """Fetch RSS feeds in parallel (+ optional Exa discovery & Firecrawl extraction), dedup, assign [S#]."""
    exa_key = os.getenv("EXA_API_KEY", "").strip()
    firecrawl_key = os.getenv("FIRECRAWL_API_KEY", "").strip()
    results_by_idx: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=RSS_MAX_WORKERS) as pool:
        futures = {pool.submit(_fetch_single_feed, idx, feed): idx for idx, feed in enumerate(RSS_FEEDS)}
        for fut in as_completed(futures):
            res = fut.result()
            results_by_idx[res["feed_idx"]] = res

    raw_items: list[dict[str, Any]] = []
    failed_feeds: list[str] = []
    pillar_counts: dict[str, int] = {}
    feed_sections: list[dict[str, Any]] = []

    for idx, feed in enumerate(RSS_FEEDS):
        res = results_by_idx[idx]
        count = len(res["items"])
        pillar = str(feed.get("pillar", "other"))
        pillar_counts[pillar] = pillar_counts.get(pillar, 0) + count
        if res["error"]:
            failed_feeds.append(feed["name"])
            print(f"[WARN] Failed {feed['name']}: {res['error']}", file=sys.stderr)
        print(f"[INFO] {feed['name']}: {count} items" + (" (err)" if res["error"] else ""))
        raw_items.extend(res["items"])
        feed_sections.append({**feed, "items": [], "error": res["error"]})

    # Optional Exa semantic search layer (adds direct URLs + clean highlights for free).
    exa_queries_ok = 0
    exa_items_count = 0
    if exa_key:
        exa_sections, exa_queries_ok, exa_items_count = fetch_exa_sections(exa_key, now_ist or datetime.now(IST))
        for es in exa_sections:
            base_idx = len(feed_sections)
            for it in es["items"]:
                it["feed_idx"] = base_idx
                raw_items.append(it)
                p = str(es.get("pillar", "other"))
                pillar_counts[p] = pillar_counts.get(p, 0) + 1
            feed_sections.append({**es, "items": []})

    for pillar, total in pillar_counts.items():
        if total == 0:
            print(f"[WARN] Pillar feed group '{pillar}' returned 0 items!", file=sys.stderr)

    deduped_items, removed_dupes = dedup_feed_items(raw_items)
    print(f"[INFO] Deduplicated feeds: {len(raw_items)} raw -> {len(deduped_items)} unique ({removed_dupes} removed)")

    # Optional Firecrawl scrape (prioritizing official RBI/SEBI/Fed releases & PDFs) with HTMLParser fallback.
    per_feed_body_count: dict[int, int] = {}
    body_targets: list[dict[str, Any]] = []
    for item in deduped_items:
        url = item.get("link", "")
        fidx = int(item.get("feed_idx", -1))
        if not host_matches(url, BODY_FETCH_DOMAINS):
            continue
        if per_feed_body_count.get(fidx, 0) >= BODY_FETCH_PER_FEED:
            continue
        per_feed_body_count[fidx] = per_feed_body_count.get(fidx, 0) + 1
        body_targets.append(item)

    bodies_enriched = 0
    firecrawl_enriched = 0
    if body_targets:
        firecrawl_targets: list[dict[str, Any]] = []
        html_targets: list[dict[str, Any]] = []
        if firecrawl_key:
            # Prioritize official regulatory releases (and PDFs) inside the free-tier daily cap.
            prioritized = sorted(
                body_targets,
                key=lambda x: (0 if host_matches(x["link"], OFFICIAL_REGULATOR_DOMAINS) else 1, x.get("feed_idx", 99)),
            )
            firecrawl_targets = prioritized[:FIRECRAWL_MAX_PAGES]
            fc_urls = {x["link"] for x in firecrawl_targets}
            html_targets = [x for x in body_targets if x["link"] not in fc_urls]
        else:
            html_targets = body_targets

        if firecrawl_targets:
            with ThreadPoolExecutor(max_workers=4) as pool:
                fc_futs = {pool.submit(fetch_via_firecrawl, it["link"], firecrawl_key): it for it in firecrawl_targets}
                for fut in as_completed(fc_futs):
                    it = fc_futs[fut]
                    md_text = fut.result()
                    if md_text and len(md_text) >= 160:
                        it["summary"] = md_text
                        bodies_enriched += 1
                        firecrawl_enriched += 1
                    else:
                        html_targets.append(it)

        if html_targets:
            with ThreadPoolExecutor(max_workers=BODY_FETCH_MAX_WORKERS) as pool:
                body_futs = {pool.submit(fetch_article_body, it["link"]): it for it in html_targets}
                for fut in as_completed(body_futs):
                    it = body_futs[fut]
                    body_text = fut.result()
                    if body_text and len(body_text) > len(it.get("summary", "")) and len(body_text) >= 160:
                        it["summary"] = body_text
                        bodies_enriched += 1

        print(
            f"[INFO] Enriched {bodies_enriched}/{len(body_targets)} public direct articles "
            f"(firecrawl={firecrawl_enriched}, html_fallback={bodies_enriched - firecrawl_enriched})"
        )

    # Assign deterministic [S#] IDs after dedup & body enrichment.
    source_registry: dict[str, dict[str, Any]] = {}
    next_id = 1
    for item in deduped_items:
        link = item.get("link", "")
        sid = ""
        if link.startswith(("http://", "https://")):
            sid = f"S{next_id}"
            next_id += 1
            source_registry[sid] = {
                "id": sid,
                "title": item["title"],
                "publisher": item["publisher"],
                "url": link,
                "published": item["published"],
                "is_official": bool(item.get("is_official")),
                "feed_name": item["feed_name"],
            }
        item["source_id"] = sid
        feed_sections[int(item["feed_idx"])]["items"].append(item)

    feed_health = {
        "feeds_ok": len(RSS_FEEDS) - len(failed_feeds),
        "feeds_total": len(RSS_FEEDS),
        "failed_feeds": failed_feeds,
        "raw_items": len(raw_items),
        "unique_items": len(deduped_items),
        "dupes_removed": removed_dupes,
        "bodies_enriched": bodies_enriched,
        "firecrawl_enriched": firecrawl_enriched,
        "exa_enabled": bool(exa_key),
        "exa_queries_ok": exa_queries_ok,
        "exa_items": exa_items_count,
    }
    return feed_sections, source_registry, feed_health


def _facts_by_source(fact_ledger: list[dict[str, Any]] | None) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for f in fact_ledger or []:
        sid = str(f.get("source_id") or "")
        raw = str(f.get("raw") or "").strip()
        if sid and raw and f.get("kind") == "source_fact":
            bucket = grouped.setdefault(sid, [])
            if len(bucket) < 6 and raw not in bucket:
                bucket.append(raw)
    return grouped


def format_feeds_block(
    feed_sections: list[dict[str, Any]],
    group_letter: str,
    fact_ledger: list[dict[str, Any]] | None = None,
) -> str:
    facts_map = _facts_by_source(fact_ledger)
    lines: list[str] = []
    for section in feed_sections:
        if group_letter not in str(section.get("group", "")):
            continue
        section_items = [it for it in section["items"] if group_letter in str(it.get("groups", section.get("group", "")))]
        lines.append(f"### {section['name']} ({section['region']})")
        if section["error"]:
            lines.append(f"- [Feed unavailable: {section['error']}]")
        if not section_items:
            lines.append("- No unique items returned.")
        else:
            for item in section_items:
                sid_raw = item.get("source_id") or ""
                sid = f"[{sid_raw}] " if sid_raw else ""
                snippet = item.get("summary") or "No snippet available."
                facts_tag = f" | Facts: {', '.join(facts_map[sid_raw])}" if sid_raw in facts_map else ""
                lines.append(f"- {sid}{item['publisher']} | {item['published']} | {item['title']} | {snippet}{facts_tag}")
        lines.append("")
    # Also include items merged from another group into this group (if any).
    merged_extras = [
        it
        for sec in feed_sections
        if group_letter not in str(sec.get("group", ""))
        for it in sec["items"]
        if group_letter in str(it.get("groups", ""))
    ]
    if merged_extras:
        lines.append("### Cross-Referenced Releases")
        for item in merged_extras:
            sid_raw = item.get("source_id") or ""
            sid = f"[{sid_raw}] " if sid_raw else ""
            snippet = item.get("summary") or "No snippet available."
            facts_tag = f" | Facts: {', '.join(facts_map[sid_raw])}" if sid_raw in facts_map else ""
            lines.append(f"- {sid}{item['publisher']} | {item['published']} | {item['title']} | {snippet}{facts_tag}")
        lines.append("")
    return "\n".join(lines).strip()


def format_active_threads_block(limit: int = 10) -> str:
    """Summarize active ongoing storylines from data/threads.json for prompt continuity."""
    if not THREADS_JSON_PATH.exists():
        return ""
    try:
        threads = json.loads(THREADS_JSON_PATH.read_text(encoding="utf-8"))
        if not isinstance(threads, list):
            return ""
    except Exception:
        return ""
    multi = [t for t in threads if isinstance(t, dict) and len(t.get("events") or []) >= 2][:limit]
    if not multi:
        return ""
    lines = ["## Ongoing Multi-Day Story Threads (connect new updates to prior context; skip unchanged repeats)"]
    for th in multi:
        evs = (th.get("events") or [])[-2:]
        trail = " -> ".join(f"{e.get('date_key', '')}: {e.get('title', '')[:70]}" for e in evs)
        lines.append(f"- **{th.get('label', 'Thread')}** ({trail})")
    return "\n".join(lines)


def compute_flow_regime(current_date_key: str, current_flows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute cumulative 5d / 20d NSE FII & DII net cash flows from archived issues (deduped by trade date)."""
    by_cat_date: dict[str, dict[str, float]] = {}

    def _ingest(rows: list[dict[str, Any]]) -> None:
        for r in rows or []:
            cat_raw = str(r.get("category") or "").strip().upper()
            cat = "FII" if ("FII" in cat_raw or "FPI" in cat_raw) else ("DII" if "DII" in cat_raw else "")
            dt = str(r.get("date") or "").strip()
            if not cat or not dt:
                continue
            try:
                net = float(r.get("net_cr") or 0.0)
            except (TypeError, ValueError):
                continue
            by_cat_date.setdefault(cat, {})[dt] = net

    if ISSUES_DIR.exists():
        for p in sorted(ISSUES_DIR.glob("*.json")):
            if p.stem >= current_date_key:
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                _ingest((data.get("meta") or {}).get("india_flows") or [])
            except Exception:
                continue
    _ingest(current_flows)

    def _parse_nse_dt(dt_str: str) -> str:
        for fmt in ("%d-%b-%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(dt_str, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return dt_str

    summary: dict[str, Any] = {}
    for cat, dt_map in by_cat_date.items():
        ordered = sorted(dt_map.items(), key=lambda kv: _parse_nse_dt(kv[0]), reverse=True)
        days = len(ordered)
        summary[cat] = {
            "days": days,
            "net_5d_cr": round(sum(v for _, v in ordered[:5]), 2),
            "net_20d_cr": round(sum(v for _, v in ordered[:20]), 2),
        }
    return summary


def format_market_block(
    market_pulse: list[dict[str, Any]],
    india_flows: list[dict[str, Any]] | None = None,
    flow_regime: dict[str, Any] | None = None,
) -> str:
    if not market_pulse and not india_flows:
        return "- Live market snapshot unavailable; use only verified feed data."
    lines: list[str] = []
    for m in market_pulse:
        lo = m.get("range_low", m["price"])
        hi = m.get("range_high", m["price"])
        as_of = f" · {m['as_of']}" if m.get("as_of") else ""
        regime_parts: list[str] = []
        if m.get("chg_30d_bps") is not None:
            regime_parts.append(f"30d: {m['chg_30d_bps']:+d} bps")
        elif m.get("chg_30d_pct") is not None:
            regime_parts.append(f"30d: {m['chg_30d_pct']:+.2f}%")
        if m.get("pct_rank_30d") is not None:
            regime_parts.append(f"{m['pct_rank_30d']}th pctile")
        regime_str = f", {', '.join(regime_parts)}" if regime_parts else ""
        lines.append(
            f"- {m['label']}: {m['prefix']}{m['price']:,.2f}{m['suffix']} "
            f"({m['change_pct']:+.2f}% 1D, 7d: {lo:,.2f}–{hi:,.2f}{regime_str}{as_of})"
        )
    for f in india_flows or []:
        dt = f" · {f['date']}" if f.get("date") else ""
        cat_key = "FII" if ("FII" in f["category"].upper() or "FPI" in f["category"].upper()) else "DII"
        cum_part = ""
        if flow_regime and cat_key in flow_regime and flow_regime[cat_key].get("days", 0) >= 2:
            cum_part = f", {min(5, flow_regime[cat_key]['days'])}d cum: ₹{flow_regime[cat_key]['net_5d_cr']:+,.2f} cr"
        lines.append(
            f"- NSE Cash Flow ({f['category']}): Net ₹{f['net_cr']:+,.2f} crore "
            f"(Buy ₹{f['buy_cr']:,.2f} cr / Sell ₹{f['sell_cr']:,.2f} cr{cum_part}{dt})"
        )
    return "\n".join(lines)


def build_part_a_prompt(
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    india_flows: list[dict[str, Any]] | None = None,
    recent_headlines: list[str] | None = None,
    fact_ledger: list[dict[str, Any]] | None = None,
    flow_regime: dict[str, Any] | None = None,
) -> str:
    is_extended = now_ist.weekday() in (0, 5, 6)
    window = (
        "48–72 hour weekend/Monday lookback (explicitly state exact dates)"
        if is_extended
        else "past 24–48 hours (note exact date of each item)"
    )
    date_label = now_ist.strftime("%A, %d %B %Y")
    feeds_block = format_feeds_block(feed_sections, "A", fact_ledger)
    market_block = format_market_block(market_pulse, india_flows, flow_regime)
    threads_txt = format_active_threads_block()
    threads_block = f"\n{threads_txt}\n" if threads_txt else ""
    recent_block = (
        "\n## Previously Covered (Last 3 Days — avoid repeating unchanged stories; include only if there is a material update)\n"
        + "\n".join(f"- {h}" for h in recent_headlines)
        + "\n"
        if recent_headlines
        else ""
    )

    return f"""Author **PART 1 of 2** of the **Daily Brief** for **{date_label}** ({now_ist.strftime('%H:%M IST')}).
Target length for Part 1: **1,900–2,200 tight, fully sourced words** (strictly concise — no bloat, no ASCII boxes, no fenced code blocks).
**Coverage window:** {window}.

## Verified Live Market Snapshot (reference figures plainly as Market Snapshot — never [Snapshot])
{market_block}
{threads_block}{recent_block}
## Feed Snapshot (Part A — cite using plain [S#] IDs without backticks; copy figures strictly from each source's own snippet and `Facts:` tag; never borrow numbers across different [S#] items)
{feeds_block}

## REQUIRED EXACT MARKDOWN STRUCTURE FOR PART 1

## At a Glance
A Markdown table with EXACT columns:
| Pillar | Development | Key Metric / Date | Takeaway |
Include **EXACTLY 7 rows** — one headline row for each pillar: Macroeconomics, Markets & Deals, Direct Tax & Litigation, Indirect Tax & GST, Corporate Law & SEBI, Accounting & ESG, Real Estate & Infra. For Pillars 1–4, each row must match a story actually analyzed below (never invent unrelated rows).

## Deep-Dive Spotlight: [Specific Compelling Title]
Write **380–480 words** on the single highest-impact development of the day with these EXACT three `###` subsections (NO playbook, NO action checklist, NO ASCII diagrams; cite plain [S#] once per factual claim):
### What Happened & Key Numbers
### How It Transmits
### Second-Order Effects & What to Watch

Now write Pillars 1 through 4. Include **2–4 tightly analyzed items per pillar** — use fewer items rather than padding or inventing when feeds are thin. In **Pillar 2 (Markets)**, briefly weave in today's verified live market movers (Nifty 50, Sensex, S&P 500, USD/INR, Brent, Gold, US 10Y) from the Market Snapshot.

## 1. Macroeconomics (India & Global)
## 2. Markets, FII/DII & Corporate Deals
## 3. Direct Tax & Litigation
## 4. Indirect Tax, GST & Customs

**MANDATORY ITEM FORMAT (keep headline on ONE single line; standardized DD Mon YYYY · [S#] reference; no backticks around [S#]):**
- **Short Specific Headline (DD Mon YYYY · [S#]):**
  - **Numbers & Context:** Exact figures in the source's original unit, bps/percentage changes, thresholds, prior comparisons, effective dates strictly from the snippet/body text or Market Snapshot. If a detail is absent, write "details in full release" — never guess from memory.
  - **Why It Matters:** 2–3 crisp sentences on financial-statement, earnings, valuation, tax, policy, or second-order market implications."""


def extract_part_a_summary(part_a_md: str) -> str:
    """Extract all Part A item headlines + key numeric facts/claims for Part B coherence."""
    lines = part_a_md.replace("\r\n", "\n").split("\n")
    spotlight = extract_spotlight_title(part_a_md)
    headlines: list[str] = []
    numeric_facts: list[str] = []
    seen_facts: set[str] = set()
    numeric_pat = re.compile(
        r"(?:\d+(?:\.\d+)?\s*(?:%|bps|bp|crore|cr|lakh|billion|bn|million|mn|trillion|tn|x|years?|yr)\b|"
        r"[₹$€£]\s*\d|\b(?:10Y|2Y|G-Sec|yield|repo|CPI|GDP|WPI|PMI|Sensex|Nifty|S&P|DXY|Brent|INR)\b[^.;\n]{0,45}\d)",
        re.IGNORECASE,
    )

    current_pillar = ""
    for raw in lines:
        s = raw.strip()
        if s.startswith("## "):
            current_pillar = s[3:].strip()
            continue
        if re.match(r"^[-*]\s+\*\*", raw) and not raw.startswith("  "):
            clean_h = re.sub(r"\s*·?\s*\[S\d+\]", "", s[2:])
            clean_h = re.sub(r"\s+", " ", clean_h).strip().rstrip(":")
            prefix = f"[{current_pillar}] " if current_pillar else ""
            headlines.append(f"- {prefix}{clean_h}")
            continue
        if numeric_pat.search(s):
            compact = re.sub(r"^[-*]\s+", "", s)
            compact = re.sub(r"\*\*Numbers & Context:\*\*\s*", "", compact)
            compact = re.sub(r"\*\*Why It Matters:\*\*\s*", "", compact)
            compact = re.sub(r"\s*\[S\d+\]", "", compact)
            compact = truncate_words(compact, 210)
            if compact not in seen_facts and len(numeric_facts) < 28:
                seen_facts.add(compact)
                numeric_facts.append(f"- {compact}")

    parts: list[str] = []
    if spotlight:
        parts.append(f"Spotlight topic (do NOT repeat): {spotlight}")
    if headlines:
        parts.append("Part A headlines (do NOT repeat in Pillars 5–7 or Quick Hits Radar):\n" + "\n".join(headlines))
    if numeric_facts:
        parts.append("Part A numeric facts & claims (stay 100% consistent; never contradict yields, FX, spreads, or dates):\n" + "\n".join(numeric_facts))
    return "\n\n".join(parts) if parts else part_a_md[:2500]


def build_part_a_radar_candidates(
    feed_sections: list[dict[str, Any]],
    part_a_md: str,
    limit: int = 10,
) -> str:
    """Pick unused Part A headlines (macro/markets/tax/GST) so Quick Hits Radar stays balanced."""
    used_low = (part_a_md or "").lower()
    candidates: list[str] = []
    seen_pillars: dict[str, int] = {}
    for sec in feed_sections:
        if "A" not in str(sec.get("group", "")):
            continue
        pillar = str(sec.get("pillar", "other"))
        for item in sec.get("items", []):
            sid = item.get("source_id", "")
            title = item.get("title", "")
            if not sid or not title:
                continue
            toks = [t for t in title_tokens(title) if len(t) >= 4]
            if toks and sum(1 for t in toks if t in used_low) / len(toks) >= 0.6:
                continue
            if seen_pillars.get(pillar, 0) >= 3:
                continue
            seen_pillars[pillar] = seen_pillars.get(pillar, 0) + 1
            candidates.append(f"- [{sid}] {item['publisher']} | {item['published']} | {title}")
            if len(candidates) >= limit:
                return "\n".join(candidates)
    return "\n".join(candidates)


def build_part_b_prompt(
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    part_a_summary: str,
    part_a_radar_extras: str = "",
    india_flows: list[dict[str, Any]] | None = None,
    recent_headlines: list[str] | None = None,
    fact_ledger: list[dict[str, Any]] | None = None,
    flow_regime: dict[str, Any] | None = None,
) -> str:
    date_label = now_ist.strftime("%A, %d %B %Y")
    feeds_block = format_feeds_block(feed_sections, "B", fact_ledger)
    market_block = format_market_block(market_pulse, india_flows, flow_regime)
    threads_txt = format_active_threads_block()
    threads_block = f"\n{threads_txt}\n" if threads_txt else ""
    extras_block = (
        f"\n## Unused Part A Headlines (pick 4–5 for Quick Hits Radar so Radar covers Macro/Markets/Tax/GST too)\n{part_a_radar_extras}\n"
        if part_a_radar_extras
        else ""
    )
    recent_block = (
        "\n## Previously Covered (Last 3 Days — avoid repeating unchanged stories)\n"
        + "\n".join(f"- {h}" for h in recent_headlines)
        + "\n"
        if recent_headlines
        else ""
    )

    return f"""Author **PART 2 of 2** of the **Daily Brief** for **{date_label}**.
Target length for Part 2: **1,600–1,900 tight, fully sourced words** (strictly concise — no bloat, no ASCII boxes, no fenced code blocks).
Do NOT repeat At a Glance, Spotlight, or Pillars 1–4. Do NOT contradict any figure from Part A below.

## Already Covered in Part 1 (for coherence & non-duplication)
{part_a_summary}
{threads_block}{recent_block}
## Verified Live Market Snapshot
{market_block}
{extras_block}
## Feed Snapshot (Part B — cite using plain [S#] IDs without backticks; copy figures strictly from each source's own snippet and `Facts:` tag; never borrow numbers across different [S#] items)
{feeds_block}

## REQUIRED EXACT MARKDOWN STRUCTURE FOR PART 2

Write Pillars 5 through 7 with **2–4 tightly analyzed items per pillar** — use fewer items rather than padding or inventing when feeds are thin. Keep Accounting/ESG items strictly about financial reporting, audit, or BRSR/sustainability (do not place generic renewable manufacturing news under Accounting & ESG).

## 5. Corporate Law, SEBI, IBC & FEMA
## 6. Accounting, Audit & ESG Reporting
## 7. Real Estate, REITs & Infrastructure

**MANDATORY ITEM FORMAT (keep headline on ONE single line; standardized DD Mon YYYY · [S#] reference; no backticks around [S#]):**
- **Short Specific Headline (DD Mon YYYY · [S#]):**
  - **Numbers & Context:** Exact figures in the source's original unit, effective dates, rules, thresholds, prior comparisons strictly from the snippet/body text or Market Snapshot. If a detail is absent, write "details in full release" — never guess from memory.
  - **Why It Matters:** 2–3 crisp sentences on governance, disclosure, Ind AS / US GAAP / IFRS / BRSR, covenant, valuation, or broader market/sector implications.

## Quick Hits Radar
Include **10–14 rapid 1-line bullet alerts** spanning BOTH Part A (4–5 bullets from Unused Part A Headlines above) and Part B (6–9 bullets) not already covered in Spotlight or Pillars 1–7. Format each line strictly as:
- **Category:** Concise factual headline and key context (DD Mon YYYY · [S#]).

## Upcoming Dates & Macro Calendar
A Markdown table with EXACT columns:
| Date | Jurisdiction / Body | Event or Due Date | Why It Matters |
Include **6–8 imminent regulatory milestones, macro releases, or key dates** from {now_ist.strftime("%d %B %Y")} onward (always include exact DD Month YYYY dates and cite [S#] for every feed-sourced event)."""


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
                wait = min(20, (2 ** attempt) * 2)
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait = max(wait, min(20, int(retry_after)))
                if attempt < max_retries:
                    print(
                        f"[WARN] {provider_name} HTTP {resp.status_code} "
                        f"(attempt {attempt}/{max_retries}); retry in {wait}s...",
                        file=sys.stderr,
                    )
                    last_error = RuntimeError(f"HTTP {resp.status_code}: {body_preview}")
                    time.sleep(wait)
                    continue
                print(
                    f"[WARN] {provider_name} HTTP {resp.status_code} "
                    f"(attempt {attempt}/{max_retries}); no retries left.",
                    file=sys.stderr,
                )
                last_error = RuntimeError(f"HTTP {resp.status_code}: {body_preview}")
                raise last_error
            if resp.status_code >= 400:
                raise RuntimeError(f"{provider_name} HTTP {resp.status_code}: {resp.text[:1000]}")
            return resp.json()
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries:
                wait = min(20, (2 ** attempt) * 2)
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
        title = re.sub(r"\s+", " ", (src.get("title") or "").strip())
        publisher = clean_publisher_label(src.get("publisher") or "", url)
        if not title:
            title = publisher
        cleaned.append(
            {
                "id": str(src.get("id") or ""),
                "title": title,
                "publisher": publisher,
                "url": url,
                "group": str(src.get("group") or "other"),
            }
        )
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
            uri = str(web["uri"]).strip()
            sources.append({"title": str(web.get("title") or ""), "publisher": clean_publisher_label("", uri), "url": uri})
    return markdown, normalize_sources(sources)


def call_gemini_pass(
    prompt: str,
    api_key: str,
    model: str,
    *,
    pass_label: str,
    try_search: bool = False,
) -> tuple[str, list[dict[str, str]], str, bool]:
    """Run one Gemini pass; returns (markdown, sources, model_label, search_used_or_available)."""
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    candidate_models = [model] + [m for m in GEMINI_FREE_FALLBACK_MODELS if m != model]

    modes: list[bool] = [True, False] if try_search else [False]
    last_err: Exception | None = None
    search_available = try_search

    for use_search in modes:
        if use_search and not search_available:
            continue
        for m in candidate_models:
            url = f"{GEMINI_API_BASE_URL}/{m}:generateContent"
            prompt_text = (
                prompt
                if use_search
                else (
                    prompt
                    + "\n\nNOTE: Live web-search tool is disabled for this call. "
                    "Rely strictly on the Verified Live Market Snapshot and feed snapshot above. "
                    "Do NOT invent any missing figures or citations — write 'details in full release' when needed."
                )
            )
            payload: dict[str, Any] = {
                "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
                "generationConfig": {"temperature": 0.25, "maxOutputTokens": 16384},
            }
            if use_search:
                payload["tools"] = [{"google_search": {}}]

            mode = "google_search" if use_search else "rss-only"
            print(f"[INFO] [{pass_label}] Calling model={m} mode={mode}")
            try:
                data = post_with_retry(
                    url,
                    headers=headers,
                    payload=payload,
                    provider_name=f"Gemini-{pass_label}({m}/{mode})",
                    max_retries=1 if use_search else MAX_API_RETRIES,
                )
                text, sources = _extract_gemini_response(data)
                return text, sources, f"{m} ({mode})", use_search
            except RuntimeError as exc:
                last_err = exc
                if use_search and "QUOTA_EXHAUSTED" in str(exc):
                    search_available = False
                    print(
                        f"[INFO] [{pass_label}] Search grounding quota/billing blocked; falling back to RSS-only.",
                        file=sys.stderr,
                    )
                    break
                print(f"[WARN] [{pass_label}] {m}/{mode} failed: {str(exc)[:220]}", file=sys.stderr)
                continue

    raise RuntimeError(f"[{pass_label}] All Gemini attempts failed: {last_err}")


def call_openrouter_pass(
    prompt: str,
    api_key: str,
    model: str,
    *,
    use_search: bool = False,
) -> tuple[str, list[dict[str, str]], str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/sumitmunne12-cell/ca-daily-brief",
        "X-Title": "CA Daily Brief",
    }
    payload: dict[str, Any] = {
        "model": model,
        "instructions": SYSTEM_INSTRUCTION,
        "input": prompt,
        "temperature": 0.25,
        "max_output_tokens": 16384,
    }
    if use_search:
        payload["tools"] = [
            {
                "type": "openrouter:web_search",
                "parameters": {"engine": "native", "max_results": 10, "max_total_results": 25},
            }
        ]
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
                    uri = str(ann["url"]).strip()
                    sources.append({"title": str(ann.get("title") or ""), "publisher": clean_publisher_label("", uri), "url": uri})
    text = "\n".join(chunks).strip()
    if not text:
        raise RuntimeError("OpenRouter returned empty output.")
    mode_label = "openrouter_web_search" if use_search else "rss-only"
    return text, normalize_sources(sources), f"{data.get('model') or model} ({mode_label})"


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


def replace_markdown_links(markdown: str, replacer: Any) -> str:
    """Scan [label](url) supporting balanced nested parentheses in URLs and labels."""
    out: list[str] = []
    i = 0
    n = len(markdown)
    while i < n:
        if markdown[i] == "[":
            # Find matching ']' (handle simple non-nested label text).
            close_b = markdown.find("]", i + 1)
            if close_b != -1 and close_b + 1 < n and markdown[close_b + 1] == "(":
                url_start = close_b + 2
                j = url_start
                depth = 1
                while j < n and depth > 0:
                    ch = markdown[j]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    elif ch.isspace() and depth == 1:
                        break
                    j += 1
                if depth == 0 and j > url_start:
                    label = markdown[i + 1 : close_b]
                    url = markdown[url_start:j].strip()
                    if url.startswith(("http://", "https://")):
                        out.append(replacer(label, url))
                        i = j + 1
                        continue
        out.append(markdown[i])
        i += 1
    return "".join(out)


def resolve_citation_tags(
    markdown: str,
    source_registry: dict[str, dict[str, Any]],
) -> tuple[str, set[str], int]:
    """Deterministically resolve [S#] IDs to [Publisher](exact_url); strip backticks & unknown IDs."""
    # Unwrap inline backticks around citation tags (e.g. `[S1]` or `[S1], [S2]` -> [S1], [S2]).
    text = re.sub(
        r"`(\s*\[S\d+(?:\s*[,;]\s*S\d+)*\](?:\s*[,;·]\s*\[S\d+(?:\s*[,;]\s*S\d+)*\])*\s*)`",
        lambda m: m.group(1).strip(),
        markdown,
    )
    # Expand comma/semicolon grouped tags like [S1, S2] -> [S1], [S2].
    text = re.sub(
        r"\[(S\d+(?:\s*[,;]\s*S\d+)+)\](?!\()",
        lambda m: ", ".join(f"[{tok.strip()}]" for tok in re.split(r"[,;]", m.group(1)) if tok.strip()),
        text,
    )
    cited_ids: set[str] = set()
    unknown_count = 0

    def _swap(match: re.Match[str]) -> str:
        nonlocal unknown_count
        sid = match.group(1)
        entry = source_registry.get(sid)
        if not entry:
            unknown_count += 1
            return ""
        cited_ids.add(sid)
        pub = clean_publisher_label(entry.get("publisher") or "", entry["url"])
        return f"[{pub}]({entry['url']})"

    # Only resolve standalone [S#] tags, never existing markdown link labels followed by '('.
    resolved = re.sub(r"\[(S\d+)\](?!\()", _swap, text)
    # Deduplicate consecutive identical links (e.g. [RBI](same_url), [RBI](same_url) -> [RBI](same_url)).
    resolved = re.sub(
        r"(\[[^\]]+\]\((https?://[^)\s]+)\))(?:\s*[,;·]\s*\[[^\]]+\]\(\2\))+",
        r"\1",
        resolved,
    )
    # Replace stray invented [Snapshot] labels cleanly.
    resolved = re.sub(r"\s*\[(?:Verified\s+)?(?:Market\s+)?Snapshot\]", " (Market Snapshot)", resolved, flags=re.IGNORECASE)
    resolved = re.sub(r"\)\s*\(Market Snapshot\)", ", Market Snapshot)", resolved)
    if unknown_count:
        # Clean orphaned punctuation/spacing left after stripping unknown [S#] tags.
        resolved = re.sub(r"\s*·\s*(?=\))", "", resolved)
        resolved = re.sub(r"\(\s*·\s*", "(", resolved)
        resolved = re.sub(r",\s*,+", ",", resolved)
        resolved = re.sub(r"\(\s*\)", "", resolved)
        resolved = re.sub(r"[ \t]{2,}", " ", resolved)
        resolved = re.sub(r"[ \t]+([.,;:)])", r"\1", resolved)
    return resolved, cited_ids, unknown_count


def strip_unverified_links(markdown: str, allowed_urls: set[str]) -> str:
    """Secondary safety net: downgrade any inline [text](url) whose URL was not fetched/grounded."""
    return replace_markdown_links(
        markdown,
        lambda label, url: f"[{label}]({url})" if url in allowed_urls else label,
    )


def build_stored_sources(
    source_registry: dict[str, dict[str, Any]],
    cited_ids: set[str],
    cited_urls: set[str],
    web_sources: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Store ALL cited sources + ALL official releases, capping only extra uncited headlines."""
    cited: list[dict[str, str]] = []
    official: list[dict[str, str]] = []
    other: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for sid, entry in source_registry.items():
        url = entry["url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)
        obj = {
            "id": sid,
            "title": entry["title"],
            "publisher": entry["publisher"],
            "url": url,
        }
        if sid in cited_ids or url in cited_urls:
            cited.append({**obj, "group": "cited"})
        elif entry.get("is_official"):
            official.append({**obj, "group": "official"})
        else:
            other.append({**obj, "group": "other"})

    for wsrc in web_sources:
        url = wsrc["url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)
        grp = "cited" if url in cited_urls else "other"
        obj = {
            "id": "",
            "title": wsrc["title"],
            "publisher": wsrc.get("publisher") or clean_publisher_label("", url),
            "url": url,
            "group": grp,
        }
        if grp == "cited":
            cited.append(obj)
        else:
            other.append(obj)

    return cited + official + other[:MAX_UNCITED_OTHER_SOURCES]


def sanitize_markdown(markdown: str) -> str:
    text = markdown.replace("\r\n", "\n")
    # Strip any unrequested fenced code / ASCII diagram blocks cleanly.
    text = re.sub(r"(?ms)^[ \t]*```[^\n]*\n.*?^[ \t]*```[ \t]*\n?", "", text)
    text = re.sub(
        r"(^- \*\*[^\n*]+?)\n([^\n]+?\*\*:?\s*)$",
        lambda m: f"{m.group(1)}{'' if m.group(1)[-1].isdigit() and m.group(2)[0].isdigit() else ' '}{m.group(2)}",
        text,
        flags=re.MULTILINE,
    )
    # Strip literal [Title] wrapper only when NOT followed by (http...) or an [S#] tag
    text = re.sub(
        r"^(-\s+\*\*)\[(?!S\d+\])([^\]]+)\](?!\()([^*\n]*\*\*:?)",
        r"\1\2\3",
        text,
        flags=re.MULTILINE,
    )
    text = re.sub(r"\n{3,}", "\n\n", text)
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

    lib_js_block = ""
    if LIBRARY_JSON_PATH.exists():
        try:
            lib_raw = LIBRARY_JSON_PATH.read_text(encoding="utf-8").strip()
            if lib_raw:
                lib_js_block = f"window.CA_BRIEF_LIBRARY = {lib_raw};\n"
        except Exception:
            lib_js_block = ""

    LATEST_JS_PATH.write_text(
        "// Auto-generated by generate_brief.py — single latest issue + tiny index + offline library.\n"
        f"window.CA_BRIEF_INDEX = {index_json.rstrip()};\n"
        f"window.CA_BRIEF_LATEST = {issue_json.rstrip()};\n"
        f"{lib_js_block}",
        encoding="utf-8",
    )
    return index_entries


def build_fact_ledger(
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    india_flows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Deterministic pre-write Fact Ledger indexing verified figures, rates, bps & statutory refs."""
    facts: list[dict[str, Any]] = []
    for m in market_pulse:
        facts.append(
            {
                "source_id": "MARKET",
                "kind": "benchmark",
                "entity": m["label"],
                "value": m["price"],
                "unit": m.get("suffix") or m.get("prefix") or "pts",
                "delta_1d_pct": m.get("change_pct"),
                "chg_30d_bps": m.get("chg_30d_bps"),
                "chg_30d_pct": m.get("chg_30d_pct"),
            }
        )
    for f in india_flows or []:
        facts.append(
            {
                "source_id": "NSE_FLOWS",
                "kind": "flow",
                "entity": f["category"],
                "value": f["net_cr"],
                "unit": "crore",
                "date": f.get("date", ""),
            }
        )
    fact_pat = re.compile(
        r"(?:₹\s*[\d,]+(?:\.\d+)?\s*(?:lakh\s*crore|crore|cr|lakh)?|"
        r"\$\s*[\d,]+(?:\.\d+)?\s*(?:trillion|billion|million|bn|tn|mn)?|"
        r"\b\d+(?:\.\d+)?\s*(?:%|bps\b|bp\b)|"
        r"\bSection\s+\d+[A-Za-z0-9()/-]*)",
        re.IGNORECASE,
    )
    for sec in feed_sections:
        for it in sec.get("items", []):
            sid = str(it.get("source_id") or "")
            if not sid:
                continue
            blob = f"{it.get('title') or ''} {it.get('summary') or ''}"
            seen_local: set[str] = set()
            for raw in fact_pat.findall(blob):
                norm = re.sub(r"\s+", " ", raw).strip()
                if norm.lower() in seen_local:
                    continue
                seen_local.add(norm.lower())
                facts.append({"source_id": sid, "kind": "source_fact", "raw": norm})
                if len(seen_local) >= 12:
                    break
    return facts


def _norm_headline_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def _extract_issue_items(markdown: str, spotlight_title: str) -> list[dict[str, str]]:
    """Extract Spotlight + pillar headline items with their first verified URL."""
    items: list[dict[str, str]] = []
    if spotlight_title:
        m_url = re.search(r"\]\((https?://[^)\s]+)\)", markdown.split("## 1.")[0])
        items.append(
            {
                "title": spotlight_title.strip(),
                "section": "Spotlight",
                "url": m_url.group(1) if m_url else "",
            }
        )
    cur_sec = ""
    for line in markdown.splitlines():
        if line.startswith("## "):
            cur_sec = line[3:].strip()
        elif line.startswith("- **") and re.match(r"^[1-7]\.\s+", cur_sec):
            m_url = re.search(r"\]\((https?://[^)\s]+)\)", line)
            title = re.sub(r"\s*\([^)]*\]\(https?://[^)]+\)[^)]*\)", "", line[2:])
            title = re.sub(r"\s*\([^)]*Market Snapshot[^)]*\)", "", title, flags=re.IGNORECASE)
            title = re.sub(r"\*\*", "", title).strip().rstrip(":").strip()
            title = re.sub(r"\s+", " ", title)
            if len(title) >= 12:
                items.append({"title": title, "section": cur_sec, "url": m_url.group(1) if m_url else ""})
        elif line.startswith("- **") and cur_sec.lower().startswith("quick hits"):
            m_url = re.search(r"\]\((https?://[^)\s]+)\)", line)
            title = re.sub(r"\s*\([^)]*\]\(https?://[^)]+\)[^)]*\)", "", line[2:])
            title = re.sub(r"\*\*", "", title).strip().rstrip(".").strip()
            title = re.sub(r"\s+", " ", title)
            if len(title) >= 15:
                items.append({"title": title, "section": "Radar", "url": m_url.group(1) if m_url else ""})
    return items


THREAD_STOPWORDS = DEDUP_STOPWORDS | {
    "percent", "crore", "lakh", "billion", "million", "year", "month", "dec", "jan",
    "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "2025", "2026", "2027",
    "market", "markets", "raises", "rises", "falls", "drops", "rules", "orders", "issues",
    "updates", "launches", "approves", "opens", "closes", "effective", "update", "review",
    "policy", "data", "fy26", "fy27", "cy26", "december", "january", "india's", "global",
    "above", "below", "keeps", "keep", "sees", "seen", "amid", "after", "near", "high", "low",
}


_THREAD_SYNONYMS: dict[str, str] = {
    "fomc": "fed",
    "federal": "fed",
    "reserve": "fed",
    "treasuries": "treasury",
    "gsec": "gsec",
    "g-sec": "gsec",
    "gilt": "bond",
    "indas": "indas",
    "incometax": "incometax",
    "cgst": "gst",
    "igst": "gst",
    "gstr": "gst",
    "reits": "reit",
    "tariffs": "tariff",
    "yields": "yield",
    "rates": "rate",
    "cuts": "cut",
    "hikes": "hike",
    "holds": "hold",
    "steady": "hold",
    "unchanged": "hold",
    "borrowings": "borrowing",
    "deposits": "deposit",
    "recoveries": "recovery",
    "defaults": "default",
    "amendments": "amendment",
    "circulars": "circular",
    "notifications": "notification",
    "filings": "filing",
    "guidelines": "guideline",
}
_THREAD_PHRASE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("federal reserve", "fed"),
    ("reserve bank of india", "rbi"),
    ("reserve bank", "rbi"),
    ("us treasury", "ustreasury"),
    ("ind as", "indas"),
    ("income tax", "incometax"),
    ("financial stability report", "fsr"),
    ("variable rate repo", "vrr"),
    ("liquidity adjustment facility", "laf"),
    ("foreign direct investment", "fdi"),
    ("external commercial borrowing", "ecb"),
    ("external commercial borrowings", "ecb"),
    ("liberalised remittance scheme", "lrs"),
    ("business responsibility and sustainability report", "brsr"),
    ("real estate investment trust", "reit"),
    ("g-sec", "gsec"),
    ("fc-gpr", "fcgpr"),
    ("mgt-7", "mgt7"),
    ("aoc-4", "aoc4"),
)
_ROUTINE_OP_PAT = re.compile(r"\b(vrr auction|t-bill auction|underwriting auction|switch auction|money market operations|scheduled banks statement)\b", re.IGNORECASE)


def _thread_tokens(title: str) -> set[str]:
    low = (title or "").lower()
    for phrase, repl in _THREAD_PHRASE_REPLACEMENTS:
        low = low.replace(phrase, repl)
    clean = re.sub(r"[^a-z0-9\s]", " ", low)
    out: set[str] = set()
    for t in clean.split():
        canon = _THREAD_SYNONYMS.get(t, t)
        if len(canon) >= 3 and not canon.isdigit() and canon not in THREAD_STOPWORDS:
            out.add(canon)
    return out


def update_story_threads(new_issue: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Maintain 90-day synonym-aware story threads in data/threads.json and return prior links per headline."""
    date_key = str(new_issue["date_key"])
    cutoff = (datetime.strptime(date_key, "%Y-%m-%d").date() - timedelta(days=MAX_THREADS_DAYS)).isoformat()

    existing_threads: list[dict[str, Any]] = []
    if THREADS_JSON_PATH.exists():
        try:
            loaded = json.loads(THREADS_JSON_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing_threads = [t for t in loaded if isinstance(t, dict) and str(t.get("last_seen", "")) >= cutoff]
        except Exception:
            existing_threads = []

    items = [
        it for it in _extract_issue_items(str(new_issue.get("markdown") or ""), str(new_issue.get("spotlight_title") or ""))
        if it["section"] != "Radar"
    ]
    item_thread_links: dict[str, list[dict[str, str]]] = {}

    for it in items:
        toks = _thread_tokens(it["title"])
        if len(toks) < 2:
            continue
        is_routine = bool(_ROUTINE_OP_PAT.search(it["title"]))
        best_thread: dict[str, Any] | None = None
        best_score = 0.0
        for th in existing_threads:
            th_toks = set(th.get("tokens") or [])
            if not th_toks:
                continue
            overlap = len(toks & th_toks)
            if overlap < 2:
                continue
            jacc = overlap / len(toks | th_toks)
            cont = overlap / min(len(toks), len(th_toks))
            th_routine = bool(_ROUTINE_OP_PAT.search(str(th.get("label") or "")))
            if is_routine or th_routine:
                # Stricter bar so distinct routine daily auctions don't collapse into one thread.
                if jacc < 0.62:
                    continue
            score = max(jacc, cont * 0.72)
            if (jacc >= 0.32 or cont >= 0.50) and score > best_score:
                best_score = score
                best_thread = th

        if best_thread is not None:
            priors = [
                {"date_key": ev["date_key"], "title": ev["title"], "url": ev.get("url", "")}
                for ev in best_thread.get("events", [])
                if ev.get("date_key") != date_key
            ][-3:]
            if priors:
                item_thread_links[_norm_headline_key(it["title"])] = priors
            events = [ev for ev in best_thread.get("events", []) if ev.get("date_key") != date_key]
            events.append({"date_key": date_key, "title": it["title"], "section": it["section"], "url": it["url"]})
            best_thread["events"] = events[-12:]
            best_thread["last_seen"] = date_key
            best_thread["tokens"] = sorted(set(best_thread.get("tokens") or []) | toks)[:18]
        else:
            tid = re.sub(r"[^a-z0-9]+", "-", it["title"].lower()).strip("-")[:42] or f"th-{date_key}"
            existing_threads.append(
                {
                    "id": tid,
                    "label": truncate_words(it["title"], 72),
                    "first_seen": date_key,
                    "last_seen": date_key,
                    "tokens": sorted(toks)[:14],
                    "events": [{"date_key": date_key, "title": it["title"], "section": it["section"], "url": it["url"]}],
                }
            )

    existing_threads.sort(key=lambda t: (len(t.get("events") or []), str(t.get("last_seen") or "")), reverse=True)
    existing_threads = existing_threads[:MAX_THREADS_STORED]
    THREADS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    THREADS_JSON_PATH.write_text(json.dumps(existing_threads, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return item_thread_links


_LIB_BODY_PATTERNS: list[tuple[str, str]] = [
    ("Supreme Court", r"\bSupreme Court\b"),
    ("High Court", r"\bHigh Court\b"),
    ("ITAT", r"\bITAT\b"),
    ("GSTAT", r"\bGSTAT\b"),
    ("CESTAT", r"\bCESTAT\b"),
    ("NCLAT", r"\bNCLAT\b"),
    ("NCLT", r"\bNCLT\b"),
    ("RBI", r"\bRBI\b|Reserve Bank of India"),
    ("SEBI", r"\bSEBI\b"),
    ("CBDT", r"\bCBDT\b"),
    ("CBIC", r"\bCBIC\b"),
    ("MCA", r"\bMCA\b|Ministry of Corporate Affairs"),
    ("IBBI", r"\bIBBI\b"),
    ("ICAI", r"\bICAI\b"),
    ("NFRA", r"\bNFRA\b"),
    ("FASB", r"\bFASB\b"),
    ("PCAOB", r"\bPCAOB\b"),
    ("IASB / IFRS", r"\bIASB\b|\bIFRS\b"),
    ("Federal Reserve", r"\bFOMC\b|Federal Reserve"),
]

_LIB_STATUTE_PATTERNS: list[tuple[str, str]] = [
    ("Income-tax Act", r"income tax|Section\s+(?:9|36|37|43B|148|14A)\b|ITAT|CBDT|TDS|DTAA|faceless assessment|transfer pricing"),
    ("GST / Indirect Tax", r"\bGST\b|GSTAT|GSTR|CGST|IGST|\bITC\b|input tax credit|CBIC|CESTAT|customs|Modvat|excise"),
    ("IBC / Insolvency", r"\bIBC\b|IBBI|NCLT|NCLAT|CIRP|insolvency|liquidation"),
    ("FEMA / Cross-Border", r"\bFEMA\b|FC-GPR|FIRMS|\bECB\b|\bLRS\b|\bODI\b|\bFDI\b|forex"),
    ("SEBI Regulations", r"\bSEBI\b|LODR|ICDR|\bAIF\b|REIT|buyback|insider trading"),
    ("Companies Act / MCA", r"\bMCA\b|Companies Act|AOC-4|MGT-7|ROC"),
    ("Ind AS / Audit / GAAP", r"Ind AS|US GAAP|\bIFRS\b|NFRA|CARO|PCAOB|FASB|peer review|statutory audit"),
    ("ESG / BRSR", r"\bBRSR\b|\bESG\b|sustainability disclosure"),
]


_LIB_REF_PAT = re.compile(
    r"\b(?:Section\s+\d+(?:\(\d+\))?(?:\([a-z0-9]+\))*|"
    r"Ind\s+AS\s+\d+|"
    r"IFRS\s+\d+|"
    r"IAS\s+\d+|"
    r"Form\s+(?:MGT-7A?|AOC-4|26AS|3CD|FC-GPR)|"
    r"GSTR-\d+[A-Z]?|"
    r"Circular\s+No\.?\s*[\w/\-]+|"
    r"Notification\s+No\.?\s*[\w/\-]+)\b",
    re.IGNORECASE,
)


def _classify_lib_entry(text: str) -> tuple[list[str], list[str], list[str]]:
    bodies = [name for name, pat in _LIB_BODY_PATTERNS if re.search(pat, text, re.IGNORECASE)]
    statutes = [name for name, pat in _LIB_STATUTE_PATTERNS if re.search(pat, text, re.IGNORECASE)]
    refs: list[str] = []
    seen_r: set[str] = set()
    for r in _LIB_REF_PAT.findall(text):
        norm = re.sub(r"\s+", " ", r).strip()
        if norm.lower() not in seen_r:
            seen_r.add(norm.lower())
            refs.append(norm)
            if len(refs) >= 6:
                break
    return bodies, statutes, refs


def _find_official_match_url(title: str, sources: list[dict[str, Any]]) -> str:
    toks = _thread_tokens(title)
    if len(toks) < 2:
        return ""
    for src in sources:
        url = str(src.get("url") or "")
        if not host_matches(url, OFFICIAL_REGULATOR_DOMAINS):
            continue
        stoks = _thread_tokens(str(src.get("title") or ""))
        if not stoks:
            continue
        overlap = len(toks & stoks)
        if overlap >= 2 and (overlap / min(len(toks), len(stoks))) >= 0.55:
            return url
    return ""


def update_regulatory_library(new_issue: dict[str, Any]) -> int:
    """Append judicial rulings, circulars, and standards updates (multi-tag + refs) to data/library.json."""
    date_key = str(new_issue["date_key"])
    cutoff = (datetime.strptime(date_key, "%Y-%m-%d").date() - timedelta(days=MAX_LIBRARY_DAYS)).isoformat()

    existing: list[dict[str, Any]] = []
    if LIBRARY_JSON_PATH.exists():
        try:
            loaded = json.loads(LIBRARY_JSON_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = [e for e in loaded if isinstance(e, dict) and str(e.get("date_key", "")) >= cutoff]
        except Exception:
            existing = []

    seen_keys = {f"{e.get('date_key')}|{_norm_headline_key(str(e.get('title', '')))}" for e in existing}
    all_sources = [s for s in (new_issue.get("sources") or []) if isinstance(s, dict)]
    src_by_url = {s.get("url"): s for s in all_sources}
    added = 0

    for it in _extract_issue_items(str(new_issue.get("markdown") or ""), str(new_issue.get("spotlight_title") or "")):
        bodies, statutes, refs = _classify_lib_entry(f"{it['section']} {it['title']}")
        if not bodies and not statutes:
            continue
        dedup_key = f"{date_key}|{_norm_headline_key(it['title'])}"
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        src = src_by_url.get(it["url"]) or {}
        primary_url = it["url"] if host_matches(it["url"], OFFICIAL_REGULATOR_DOMAINS) else _find_official_match_url(it["title"], all_sources)
        existing.append(
            {
                "id": f"{date_key}-{added + 1}",
                "date_key": date_key,
                "title": it["title"],
                "body": bodies[0] if bodies else "Regulatory",
                "bodies": bodies or ["Regulatory"],
                "statute": statutes[0] if statutes else "General",
                "statutes": statutes or ["General"],
                "refs": refs,
                "section": it["section"],
                "url": it["url"],
                "primary_url": primary_url,
                "publisher": str(src.get("publisher") or ""),
            }
        )
        added += 1

    existing.sort(key=lambda e: (str(e.get("date_key") or ""), str(e.get("body") or "")), reverse=True)
    existing = existing[:MAX_LIBRARY_ENTRIES]
    LIBRARY_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    LIBRARY_JSON_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(existing)


def _extract_numeric_tokens(text: str) -> list[float]:
    nums: list[float] = []
    for raw_n in re.findall(r"\d[\d,]*(?:\.\d+)?", text or ""):
        try:
            nums.append(float(raw_n.replace(",", "")))
        except ValueError:
            pass
    return nums


def verify_brief_integrity(
    markdown: str,
    feed_sections: list[dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    facts_indexed: int = 0,
    india_flows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Per-citation strict verifier checking ₹ lakh cr / ₹ cr / $ bn/tn / % / bps against cited sources."""
    warnings: list[str] = []
    stray_tags = re.findall(r"\[S\d+\]", markdown)
    if stray_tags:
        warnings.append(f"stray [S#] tags left: {stray_tags[:5]}")
    if "```" in markdown:
        warnings.append("fenced code block present after sanitization")
    if re.search(r"\[Snapshot\]", markdown, re.IGNORECASE):
        warnings.append("literal [Snapshot] tag remaining")

    unlinked_items = 0
    cur_sec = ""
    for line in markdown.splitlines():
        if line.startswith("## "):
            cur_sec = line
        elif re.match(r"^- \*\*", line) and re.match(r"^## ([1-7]\.|Quick Hits)", cur_sec):
            if "](http" not in line and not re.search(r"market\s+snapshot", line, re.IGNORECASE):
                unlinked_items += 1
    if unlinked_items:
        warnings.append(f"{unlinked_items} pillar/radar item(s) lack inline link")

    # Per-URL numeric index (scoped verification) + global market/flow numbers.
    per_url_nums: dict[str, list[float]] = {}
    all_corpus_nums: list[float] = []
    for sec in feed_sections:
        for it in sec.get("items", []):
            url = str(it.get("link") or "").strip()
            nums = _extract_numeric_tokens(f"{it.get('title') or ''} {it.get('summary') or ''}")
            if url:
                per_url_nums.setdefault(url, []).extend(nums)
            all_corpus_nums.extend(nums)

    market_nums: list[float] = []
    for m in market_pulse:
        for k in ("price", "change", "change_pct", "chg_5d_pct", "chg_30d_pct", "chg_5d_bps", "chg_30d_bps", "range_low", "range_high", "avg_30d", "pct_rank_30d"):
            v = m.get(k)
            if v is not None:
                try:
                    market_nums.append(abs(float(v)))
                except (TypeError, ValueError):
                    pass
    for f in india_flows or []:
        for k in ("buy_cr", "sell_cr", "net_cr"):
            v = f.get(k)
            if v is not None:
                try:
                    market_nums.append(abs(float(v)))
                except (TypeError, ValueError):
                    pass

    def _matches(val: float, pool: list[float], rel_tol: float = 0.02, abs_tol: float = 0.06) -> bool:
        return any(
            (abs(c - val) <= abs_tol) or (val > 0 and abs(c - val) / val <= rel_tol)
            for c in pool
            if c >= 0
        )

    checked_claims = 0
    matched_claims = 0
    unverified_large_figures: list[str] = []
    cross_source_mismatches: list[str] = []
    unverified_body_claims: list[str] = []

    parent_urls: list[str] = []
    cur_sec = ""
    for line in markdown.splitlines():
        if line.startswith("## "):
            cur_sec = line
            parent_urls = []
            continue
        line_urls: list[str] = []
        replace_markdown_links(line, lambda lbl, u: (line_urls.append(u) or f"[{lbl}]({u})"))
        if line.startswith("- **"):
            parent_urls = line_urls
        active_urls = line_urls or parent_urls
        # Skip table separator lines.
        if re.match(r"^\|[\s:|-]+\|$", line.strip()):
            continue

        scoped_pool: list[float] = list(market_nums)
        has_scoped_url = False
        for u in active_urls:
            if u in per_url_nums:
                scoped_pool.extend(per_url_nums[u])
                has_scoped_url = True
        primary_pool = scoped_pool if has_scoped_url else (all_corpus_nums + market_nums)

        # 1. Check high-magnitude ₹ lakh crore (with 10x shift detection).
        for m in re.finditer(r"₹\s*([\d,]+(?:\.\d+)?)\s*lakh\s*crore", line, re.IGNORECASE):
            raw_val = m.group(1)
            try:
                val_lc = float(raw_val.replace(",", ""))
            except ValueError:
                continue
            if val_lc <= 0:
                continue
            checked_claims += 1
            val_cr = val_lc * 100_000.0
            if _matches(val_lc, primary_pool) or _matches(val_cr, primary_pool):
                matched_claims += 1
            elif _matches(val_lc, all_corpus_nums) or _matches(val_cr, all_corpus_nums):
                lbl = f"CROSS_SOURCE: ₹{raw_val} lakh crore"
                if lbl not in cross_source_mismatches and len(cross_source_mismatches) < 8:
                    cross_source_mismatches.append(lbl)
            else:
                shifted_10x = (
                    _matches(val_lc * 10, primary_pool)
                    or _matches(val_cr * 10, primary_pool)
                    or _matches(val_lc / 10, primary_pool)
                    or _matches(val_lc * 10, all_corpus_nums)
                    or _matches(val_cr * 10, all_corpus_nums)
                )
                lbl = f"{'POSSIBLE_10X_SHIFT' if shifted_10x else 'UNVERIFIED'}: ₹{raw_val} lakh crore"
                if lbl not in unverified_large_figures:
                    unverified_large_figures.append(lbl)

        # 2. Check ₹ crore / $ billion / $ trillion claims.
        for m in re.finditer(r"(₹|\$)\s*([\d,]+(?:\.\d+)?)\s*(crore|cr|trillion|billion|bn|tn)\b", line, re.IGNORECASE):
            sym, raw_val, unit = m.group(1), m.group(2), m.group(3).lower()
            try:
                nv = float(raw_val.replace(",", ""))
            except ValueError:
                continue
            if nv <= 0:
                continue
            checked_claims += 1
            if _matches(nv, primary_pool):
                matched_claims += 1
            elif _matches(nv, all_corpus_nums):
                lbl = f"CROSS_SOURCE: {sym}{raw_val} {unit}"
                if lbl not in cross_source_mismatches and len(cross_source_mismatches) < 8:
                    cross_source_mismatches.append(lbl)
            else:
                lbl = f"{sym}{raw_val} {unit}"
                if lbl not in unverified_body_claims and len(unverified_body_claims) < 10:
                    unverified_body_claims.append(lbl)

        # 3. Check ALL % and bps claims across headlines AND body lines.
        for m in re.finditer(r"\b(\d+(?:\.\d+)?)\s*(%|bps\b)", line, re.IGNORECASE):
            try:
                nv = float(m.group(1))
            except ValueError:
                continue
            checked_claims += 1
            if _matches(nv, primary_pool, rel_tol=0.015, abs_tol=0.06):
                matched_claims += 1
            elif _matches(nv, all_corpus_nums, rel_tol=0.015, abs_tol=0.06):
                lbl = f"CROSS_SOURCE: {m.group(1)}{m.group(2)}"
                if lbl not in cross_source_mismatches and len(cross_source_mismatches) < 8:
                    cross_source_mismatches.append(lbl)
            else:
                lbl = f"{m.group(1)}{m.group(2)}"
                if lbl not in unverified_body_claims and len(unverified_body_claims) < 10:
                    unverified_body_claims.append(lbl)

    if unverified_large_figures:
        warnings.append("large figure check: " + "; ".join(unverified_large_figures[:5]))

    grounding_score = 100 if checked_claims == 0 else round((matched_claims / checked_claims) * 100)
    for w in warnings:
        print(f"[WARN] Verifier: {w}", file=sys.stderr)
    return {
        "passed": len(warnings) == 0,
        "grounding_score": grounding_score,
        "checked_claims": checked_claims,
        "matched_claims": matched_claims,
        "facts_indexed": facts_indexed,
        "stray_tags": len(stray_tags),
        "unlinked_items": unlinked_items,
        "unverified_large_figures": unverified_large_figures,
        "cross_source_mismatches": cross_source_mismatches,
        "unverified_body_claims": unverified_body_claims,
        "warnings": warnings,
    }


def _json_safe_sections(feed_sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    safe_secs: list[dict[str, Any]] = []
    for sec in feed_sections:
        safe_items = []
        for it in sec.get("items", []):
            copy_it = dict(it)
            if isinstance(copy_it.get("feed_names"), set):
                copy_it["feed_names"] = sorted(copy_it["feed_names"])
            safe_items.append(copy_it)
        safe_secs.append({**sec, "items": safe_items})
    return safe_secs


def finalize_and_save(
    *,
    part_a_md: str,
    part_b_md: str,
    web_sources: list[dict[str, str]],
    resolved_model: str,
    provider: str,
    search_mode: str,
    now_ist: datetime,
    feed_sections: list[dict[str, Any]],
    source_registry: dict[str, dict[str, Any]],
    market_pulse: list[dict[str, Any]],
    market_as_of: str,
    feed_health: dict[str, Any],
    india_flows: list[dict[str, Any]] | None = None,
    flow_regime: dict[str, Any] | None = None,
    facts_indexed: int = 0,
) -> int:
    date_key = now_ist.strftime("%Y-%m-%d")
    date_label = now_ist.strftime("%A, %d %B %Y")
    generated_at = now_ist.strftime("%d %b %Y, %I:%M %p IST")

    markdown = sanitize_markdown(f"{part_a_md}\n\n{part_b_md}")
    markdown, cited_ids, unknown_tags = resolve_citation_tags(markdown, source_registry)
    if unknown_tags:
        print(f"[WARN] Stripped {unknown_tags} unknown [S#] citation tag(s).", file=sys.stderr)

    allowed_urls = {entry["url"] for entry in source_registry.values()} | {s["url"] for s in web_sources}
    markdown = strip_unverified_links(markdown, allowed_urls)

    cited_urls: set[str] = set()
    counted_links: list[str] = []

    def _collect_link(label: str, url: str) -> str:
        cited_urls.add(url)
        counted_links.append(url)
        return f"[{label}]({url})"

    replace_markdown_links(markdown, _collect_link)
    inline_link_count = len(counted_links)

    verification = verify_brief_integrity(
        markdown, feed_sections, market_pulse, facts_indexed=facts_indexed, india_flows=india_flows
    )
    combined_sources = build_stored_sources(source_registry, cited_ids, cited_urls, web_sources)
    word_count = count_words(markdown)

    effective_mode = search_mode
    if feed_health.get("exa_enabled") and search_mode == "rss-only":
        effective_mode = "rss+exa"

    meta_info: dict[str, Any] = {
        "feeds_ok": feed_health["feeds_ok"],
        "feeds_total": feed_health["feeds_total"],
        "failed_feeds": feed_health["failed_feeds"],
        "search_mode": effective_mode,
        "inline_citations": inline_link_count,
        "model": resolved_model,
        "market_as_of": market_as_of,
        "raw_items": feed_health["raw_items"],
        "unique_items": feed_health["unique_items"],
        "exa_items": feed_health.get("exa_items", 0),
        "firecrawl_enriched": feed_health.get("firecrawl_enriched", 0),
        "india_flows": india_flows or [],
        "regime": flow_regime or {},
        "verification": verification,
    }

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
        "meta": meta_info,
        "market_pulse": market_pulse,
        "markdown": markdown,
        "sources": combined_sources,
    }

    item_threads = update_story_threads(new_issue)
    if item_threads:
        new_issue["threads"] = item_threads
    lib_total = update_regulatory_library(new_issue)
    meta_info["library_entries"] = lib_total
    meta_info["threaded_items"] = len(item_threads)

    verifier_label = f"OK ({verification['grounding_score']}%)" if verification["passed"] else f"{len(verification['warnings'])} warn"
    saved_index = save_issue_split(new_issue, now_ist)
    print(
        f"[INFO] Saved data/issues/{date_key}.json ({word_count:,} words, "
        f"{inline_link_count} verified inline citations, {len(combined_sources)} sources, "
        f"{feed_health['feeds_ok']}/{feed_health['feeds_total']} feeds, "
        f"exa={feed_health.get('exa_items', 0)}, firecrawl={feed_health.get('firecrawl_enriched', 0)}, "
        f"threads={len(item_threads)}, library={lib_total}, verifier={verifier_label}). "
        f"Archive count: {len(saved_index)}."
    )
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate the Daily Brief edition.")
    p.add_argument("--dry-run", action="store_true", help="Test market quotes, RSS, Exa & Firecrawl without calling AI.")
    p.add_argument("--prepare", action="store_true", help="Fetch data and write build/context.json + prompt_a.md.")
    p.add_argument("--prepare-b", action="store_true", help="Build build/prompt_b.md from build/part_a.md.")
    p.add_argument("--write-fallback", action="store_true", help="Fill missing/short part_a.md or part_b.md via Gemini/OpenRouter.")
    p.add_argument("--finalize", action="store_true", help="Resolve [S#], verify integrity, and save data/ files.")
    return p.parse_args()


def _load_build_context() -> tuple[dict[str, Any], datetime]:
    ctx = json.loads(BUILD_CONTEXT_PATH.read_text(encoding="utf-8"))
    now_ist = datetime.fromisoformat(ctx["now_ist"])
    return ctx, now_ist


def _is_usable_part(path: Path, min_words: int = 400) -> bool:
    return path.exists() and count_words(path.read_text(encoding="utf-8")) >= min_words


def main() -> int:
    args = parse_args()

    # Stage 2 helper: build prompt_b.md once Part A exists (ensures A->B coherence for Claude Pro & fallbacks).
    if args.prepare_b:
        ctx, now_ist = _load_build_context()
        part_a_md = BUILD_PART_A_PATH.read_text(encoding="utf-8")
        part_a_summary = extract_part_a_summary(part_a_md)
        part_a_extras = build_part_a_radar_candidates(ctx["feed_sections"], part_a_md)
        saved_facts = json.loads(BUILD_FACTS_PATH.read_text(encoding="utf-8")) if BUILD_FACTS_PATH.exists() else []
        prompt_b = build_part_b_prompt(
            now_ist,
            ctx["feed_sections"],
            ctx["market_pulse"],
            part_a_summary,
            part_a_extras,
            ctx.get("india_flows") or [],
            ctx.get("recent_headlines") or [],
            saved_facts,
            ctx.get("flow_regime") or {},
        )
        BUILD_PROMPT_B_PATH.write_text(prompt_b, encoding="utf-8")
        print(f"[INFO] Prepared build/prompt_b.md ({len(prompt_b):,} chars)")
        return 0

    # Stage 2 fallback: fill missing/short Part A or Part B via Gemini free tier (or OpenRouter).
    if args.write_fallback:
        ctx, now_ist = _load_build_context()
        enable_search = env_flag("ENABLE_SEARCH_GROUNDING", default=False)
        provider, api_key, model = resolve_provider()
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        openrouter_model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip() or DEFAULT_OPENROUTER_MODEL
        meta = json.loads(BUILD_WRITER_META_PATH.read_text(encoding="utf-8")) if BUILD_WRITER_META_PATH.exists() else {}
        web_sources: list[dict[str, str]] = list(meta.get("web_sources") or [])
        models_used: list[str] = list(meta.get("models") or [])
        providers_used: list[str] = list(meta.get("providers") or [])
        search_mode = str(meta.get("search_mode") or "rss-only")

        need_a = not _is_usable_part(BUILD_PART_A_PATH)
        if need_a:
            prompt_a = BUILD_PROMPT_A_PATH.read_text(encoding="utf-8")
            print(f"[INFO] Fallback writing Part A via {provider}/{model}...")
            if provider == "gemini":
                try:
                    part_a_md, src_a, model_a, search_ok = call_gemini_pass(
                        prompt_a, api_key, model, pass_label="PartA", try_search=enable_search
                    )
                    if search_ok:
                        search_mode = "google_search"
                except RuntimeError:
                    if not openrouter_key:
                        raise
                    provider = "openrouter"
                    api_key, model = openrouter_key, openrouter_model
                    part_a_md, src_a, model_a = call_openrouter_pass(prompt_a, api_key, model, use_search=enable_search)
                    search_mode = "openrouter_web_search" if enable_search else "rss-only"
            else:
                part_a_md, src_a, model_a = call_openrouter_pass(prompt_a, api_key, model, use_search=enable_search)
                search_mode = "openrouter_web_search" if enable_search else "rss-only"
            BUILD_PART_A_PATH.write_text(part_a_md, encoding="utf-8")
            web_sources.extend(src_a)
            models_used.append(model_a)
            providers_used.append(provider)
            print(f"[INFO] Part A fallback done ({count_words(part_a_md):,} words via {model_a})")

        need_b = not _is_usable_part(BUILD_PART_B_PATH)
        if need_b:
            part_a_md = BUILD_PART_A_PATH.read_text(encoding="utf-8")
            part_a_summary = extract_part_a_summary(part_a_md)
            part_a_extras = build_part_a_radar_candidates(ctx["feed_sections"], part_a_md)
            saved_facts = json.loads(BUILD_FACTS_PATH.read_text(encoding="utf-8")) if BUILD_FACTS_PATH.exists() else []
            prompt_b = build_part_b_prompt(
                now_ist,
                ctx["feed_sections"],
                ctx["market_pulse"],
                part_a_summary,
                part_a_extras,
                ctx.get("india_flows") or [],
                ctx.get("recent_headlines") or [],
                saved_facts,
                ctx.get("flow_regime") or {},
            )
            BUILD_PROMPT_B_PATH.write_text(prompt_b, encoding="utf-8")
            print(f"[INFO] Fallback writing Part B via {provider}/{model}...")
            if provider == "gemini":
                try:
                    part_b_md, src_b, model_b, search_b = call_gemini_pass(
                        prompt_b, api_key, model, pass_label="PartB", try_search=enable_search
                    )
                    if search_b:
                        search_mode = "google_search"
                except RuntimeError:
                    if not openrouter_key:
                        raise
                    provider = "openrouter"
                    api_key, model = openrouter_key, openrouter_model
                    part_b_md, src_b, model_b = call_openrouter_pass(prompt_b, api_key, model, use_search=enable_search)
                    search_mode = "openrouter_web_search" if enable_search else "rss-only"
            else:
                part_b_md, src_b, model_b = call_openrouter_pass(prompt_b, api_key, model, use_search=enable_search)
                search_mode = "openrouter_web_search" if enable_search else "rss-only"
            BUILD_PART_B_PATH.write_text(part_b_md, encoding="utf-8")
            web_sources.extend(src_b)
            models_used.append(model_b)
            providers_used.append(provider)
            print(f"[INFO] Part B fallback done ({count_words(part_b_md):,} words via {model_b})")

        BUILD_WRITER_META_PATH.write_text(
            json.dumps(
                {
                    "web_sources": web_sources,
                    "models": models_used,
                    "providers": providers_used,
                    "search_mode": search_mode,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return 0

    # Stage 3: resolve [S#], verify integrity, and save data/ files.
    if args.finalize:
        ctx, now_ist = _load_build_context()
        part_a_md = BUILD_PART_A_PATH.read_text(encoding="utf-8")
        part_b_md = BUILD_PART_B_PATH.read_text(encoding="utf-8")
        meta = json.loads(BUILD_WRITER_META_PATH.read_text(encoding="utf-8")) if BUILD_WRITER_META_PATH.exists() else {}
        models_list = [str(m) for m in (meta.get("models") or []) if m]
        if not models_list:
            models_list = [os.getenv("CLAUDE_MODEL", "claude-pro").strip() or "claude-pro"]
        resolved_model = " + ".join(dict.fromkeys(models_list))
        providers_list = [str(p) for p in (meta.get("providers") or []) if p]
        provider = "+".join(dict.fromkeys(providers_list)) if providers_list else "claude-pro"
        search_mode = str(meta.get("search_mode") or "rss-only")
        return finalize_and_save(
            part_a_md=part_a_md,
            part_b_md=part_b_md,
            web_sources=list(meta.get("web_sources") or []),
            resolved_model=resolved_model,
            provider=provider,
            search_mode=search_mode,
            now_ist=now_ist,
            feed_sections=ctx["feed_sections"],
            source_registry=ctx["source_registry"],
            market_pulse=ctx["market_pulse"],
            market_as_of=ctx["market_as_of"],
            feed_health=ctx["feed_health"],
            india_flows=ctx.get("india_flows") or [],
            flow_regime=ctx.get("flow_regime") or {},
            facts_indexed=int(ctx.get("facts_indexed") or 0),
        )

    # Fetch data (shared by --dry-run, --prepare, and standalone single-command mode).
    now_ist = datetime.now(IST)
    date_key = now_ist.strftime("%Y-%m-%d")
    generated_at = now_ist.strftime("%d %b %Y, %I:%M %p IST")
    enable_search = env_flag("ENABLE_SEARCH_GROUNDING", default=False)

    print(
        f"[INFO] Starting CA Daily Brief for {date_key} ({generated_at}) "
        f"| search_grounding={enable_search} | exa={bool(os.getenv('EXA_API_KEY', '').strip())} "
        f"| firecrawl={bool(os.getenv('FIRECRAWL_API_KEY', '').strip())}"
    )
    market_pulse, market_as_of = fetch_market_pulse()
    india_flows = fetch_india_flows()
    flow_regime = compute_flow_regime(date_key, india_flows)
    recent_headlines = load_recent_headlines(date_key, days=3)
    if recent_headlines:
        print(f"[INFO] Loaded {len(recent_headlines)} recent headline(s) for cross-day dedup")
    feed_sections, source_registry, feed_health = fetch_rss_feeds(now_ist)
    fact_ledger = build_fact_ledger(feed_sections, market_pulse, india_flows)
    prompt_a = build_part_a_prompt(now_ist, feed_sections, market_pulse, india_flows, recent_headlines, fact_ledger, flow_regime)
    prompt_b = build_part_b_prompt(now_ist, feed_sections, market_pulse, "", "", india_flows, recent_headlines, fact_ledger, flow_regime)

    if args.dry_run:
        gnews_pubs = sorted(
            {
                s["publisher"]
                for s in source_registry.values()
                if is_google_news_url(s["url"])
            }
        )
        print(
            f"[INFO] Dry run OK | Market quotes: {len(market_pulse)} (as of {market_as_of or 'n/a'}) "
            f"| FII/DII: {len(india_flows)} rows | Facts ledger: {len(fact_ledger)} | Recent dedup: {len(recent_headlines)} "
            f"| Feeds: {feed_health['feeds_ok']}/{feed_health['feeds_total']} "
            f"| Failed: {feed_health['failed_feeds'] or 'none'} "
            f"| Exa: {feed_health['exa_items']} items "
            f"| Dedup: {feed_health['raw_items']} -> {feed_health['unique_items']} "
            f"({feed_health['dupes_removed']} removed, {feed_health['bodies_enriched']} enriched, "
            f"firecrawl={feed_health['firecrawl_enriched']}) "
            f"| Source IDs: {len(source_registry)} "
            f"| GNews publishers ({len(gnews_pubs)}): {', '.join(gnews_pubs[:10])}"
            f"{'...' if len(gnews_pubs) > 10 else ''} "
            f"| Part A: {len(prompt_a):,} chars | Part B: {len(prompt_b):,} chars"
        )
        return 0

    if args.prepare:
        BUILD_DIR.mkdir(parents=True, exist_ok=True)
        for stale in (BUILD_PART_A_PATH, BUILD_PART_B_PATH, BUILD_PROMPT_B_PATH, BUILD_FACTS_PATH, BUILD_WRITER_META_PATH):
            stale.unlink(missing_ok=True)
        BUILD_FACTS_PATH.write_text(json.dumps(fact_ledger, ensure_ascii=False), encoding="utf-8")
        BUILD_CONTEXT_PATH.write_text(
            json.dumps(
                {
                    "now_ist": now_ist.isoformat(),
                    "market_pulse": market_pulse,
                    "market_as_of": market_as_of,
                    "india_flows": india_flows,
                    "flow_regime": flow_regime,
                    "facts_indexed": len(fact_ledger),
                    "recent_headlines": recent_headlines,
                    "feed_sections": _json_safe_sections(feed_sections),
                    "source_registry": source_registry,
                    "feed_health": feed_health,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        BUILD_SYSTEM_PATH.write_text(SYSTEM_INSTRUCTION, encoding="utf-8")
        BUILD_PROMPT_A_PATH.write_text(prompt_a, encoding="utf-8")
        print(f"[INFO] Prepared build/context.json, facts.json ({len(fact_ledger)} facts) & prompt_a.md ({len(prompt_a):,} chars)")
        return 0

    # Standalone single-command mode (Gemini primary -> optional OpenRouter fallback).
    provider, api_key, model = resolve_provider()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    openrouter_model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip() or DEFAULT_OPENROUTER_MODEL
    print(f"[INFO] Generating 2-pass briefing via provider={provider} model={model} search={enable_search}...")

    if provider == "gemini":
        try:
            part_a_md, src_a, model_a, search_ok = call_gemini_pass(
                prompt_a, api_key, model, pass_label="PartA", try_search=enable_search
            )
            print(f"[INFO] Part A done ({count_words(part_a_md):,} words via {model_a})")
            part_a_summary = extract_part_a_summary(part_a_md)
            part_a_extras = build_part_a_radar_candidates(feed_sections, part_a_md)
            prompt_b = build_part_b_prompt(
                now_ist, feed_sections, market_pulse, part_a_summary, part_a_extras, india_flows, recent_headlines, fact_ledger, flow_regime
            )
            time.sleep(3)
            part_b_md, src_b, model_b, search_b = call_gemini_pass(
                prompt_b, api_key, model, pass_label="PartB", try_search=search_ok
            )
            print(f"[INFO] Part B done ({count_words(part_b_md):,} words via {model_b})")
            web_sources = src_a + src_b
            resolved_model = model_a if model_a == model_b else f"{model_a} + {model_b}"
            search_mode = "google_search" if (search_ok or search_b) else "rss-only"
        except RuntimeError as gemini_err:
            if not openrouter_key:
                raise
            print(
                f"[WARN] Gemini failed across all models ({str(gemini_err)[:220]}); "
                f"falling back to OpenRouter ({openrouter_model})...",
                file=sys.stderr,
            )
            provider = "openrouter"
            part_a_md, part_b_md, web_sources, resolved_model, search_mode = _run_openrouter(
                prompt_a, now_ist, feed_sections, market_pulse, openrouter_key, openrouter_model, enable_search
            )
    else:
        part_a_md, part_b_md, web_sources, resolved_model, search_mode = _run_openrouter(
            prompt_a, now_ist, feed_sections, market_pulse, api_key, model, enable_search
        )

    return finalize_and_save(
        part_a_md=part_a_md,
        part_b_md=part_b_md,
        web_sources=web_sources,
        resolved_model=resolved_model,
        provider=provider,
        search_mode=search_mode,
        now_ist=now_ist,
        feed_sections=feed_sections,
        source_registry=source_registry,
        market_pulse=market_pulse,
        market_as_of=market_as_of,
        feed_health=feed_health,
        india_flows=india_flows,
        flow_regime=flow_regime,
        facts_indexed=len(fact_ledger),
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
