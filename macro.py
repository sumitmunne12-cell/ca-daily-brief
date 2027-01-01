"""The macro table: latest and previous value of each indicator, its period, source and next release.

Every row is optional. A source that is down, or a figure that is out of date, drops its row and never
stops the brief. Trading Economics compiles the official releases; each row names the original producer.
"""
from __future__ import annotations

import csv
import html
import io
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from typing import Any

import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; CA-Daily-Brief/2.1; +https://github.com/sumitmunne12-cell/ca-daily-brief)",
    "Accept": "text/html,text/csv;q=0.9,*/*;q=0.8",
}
TIMEOUT_SECONDS = 20
TE_BASE = "https://tradingeconomics.com"
NSE_CLOSE_URL = "https://archives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}

GROUPS = ("India: growth", "India: prices", "India: money and credit", "India: external and fiscal", "Valuation and yields", "United States", "China and the euro area")

# (id, group, label, Trading Economics name, unit, producer, longest acceptable age in days from the
#  end of the period, calendar pattern in reference.json, usual release timing when no date is listed)
INDIA_ROWS = [
    ("in_gdp", 0, "GDP growth, year on year", "GDP Annual Growth Rate", "pct", "MoSPI", 170, r"GDP", "quarterly"),
    ("in_iip", 0, "Industrial production, year on year", "Industrial Production", "pct", "MoSPI", 75, r"IIP|Industrial Production", "late each month"),
    ("in_pmi", 0, "Composite PMI (above 50 is expansion)", "Composite PMI", "index", "S&P Global", 60, r"India.*PMI", "early each month"),
    ("in_cpi", 1, "CPI inflation", "Inflation Rate", "pct", "MoSPI", 60, r"India CPI", "mid-month"),
    ("in_food", 1, "Food inflation", "Food Inflation", "pct", "MoSPI", 60, r"India CPI", "mid-month"),
    ("in_wpi", 1, "Wholesale inflation (WPI)", "Producer Prices Change", "pct", "Office of the Economic Adviser", 60, r"India WPI", "mid-month"),
    ("in_credit", 2, "Bank credit growth", "Loan Growth", "pct", "RBI", 60, r"bank credit", "fortnightly"),
    ("in_deposits", 2, "Bank deposit growth", "Deposit Growth", "pct", "RBI", 60, r"bank credit", "fortnightly"),
    ("in_trade", 3, "Goods trade balance", "Balance of Trade", "usd", "Ministry of Commerce", 60, r"trade (data|balance)", "mid-month"),
    ("in_ca", 3, "Current account, quarter", "Current Account", "usd", "RBI", 200, r"balance of payments", "quarterly"),
    ("in_fx", 3, "Foreign exchange reserves", "Foreign Exchange Reserves", "usd", "RBI", 45, r"reserves", "on Fridays"),
    ("in_fiscal", 3, "Central fiscal balance, year to date", "Government Budget Value", "crore", "CGA", 75, r"fiscal deficit", "at month-end"),
]
US_ROWS = [
    ("us_cpi", 5, "US CPI inflation", "Inflation Rate", "pct", "BLS", 75, r"US CPI", "mid-month"),
    ("us_core", 5, "US core CPI inflation", "Core Inflation Rate", "pct", "BLS", 75, r"US CPI", "mid-month"),
    ("us_jobless", 5, "US unemployment rate", "Unemployment Rate", "pct", "BLS", 75, r"US employment", "early each month"),
    ("us_payrolls", 5, "US payrolls, monthly change", "Non Farm Payrolls", "thousand", "BLS", 75, r"US employment", "early each month"),
]
CHINA_ROWS = [
    ("cn_pmi", 6, "China official manufacturing PMI", "Nbs Manufacturing PMI", "index", "NBS", 60, r"China.*PMI", "at month-end"),
    ("cn_cpi", 6, "China CPI inflation", "Inflation Rate", "pct", "NBS", 75, r"China CPI", "mid-month"),
]
EURO_ROWS = [
    ("eu_cpi", 6, "Euro area inflation", "Inflation Rate", "pct", "Eurostat", 75, r"euro.*(CPI|inflation)", "early each month"),
    ("eu_rate", 6, "ECB main refinancing rate", "Interest Rate", "pct", "ECB", 75, r"ECB policy", "every six weeks"),
]


def _get(url: str) -> str:
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.text


def parse_te_table(page: str) -> dict[str, dict[str, Any]]:
    """{indicator name: {last, previous, unit, period, path}} from a country's indicators page."""
    out: dict[str, dict[str, Any]] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.DOTALL):
        cells = [
            re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c))).strip()
            for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
        ]
        link = re.search(r"href=['\"](/[^'\"]+)", row)
        if len(cells) != 7 or not link or cells[0] in out:
            continue
        period = re.fullmatch(r"([A-Z][a-z]{2})/(\d{2})", cells[6])
        try:
            last, previous = (float(c.replace(",", "")) for c in cells[1:3])
        except ValueError:
            continue
        if period and period[1] in MONTHS:
            out[cells[0]] = {
                "last": last, "previous": previous, "unit": cells[5].lower(),
                "period": date(2000 + int(period[2]), MONTHS[period[1]], 1), "path": link[1],
            }
    return out


def format_value(value: float, kind: str, unit: str) -> str:
    """Value with its unit, or '' when the page reports a unit this row does not expect."""
    sign, size = ("−" if value < 0 else ""), abs(value)
    if kind == "pct" and unit == "percent":
        text = f"{size:.2f}"
        return f"{sign}{text[:-1] if text.endswith('0') else text}%"
    if kind == "index" and unit == "points":
        return f"{size:.1f}"
    if kind == "thousand" and unit == "thousand":
        return f"{sign}{size:,.0f},000" if size else "0"
    if kind == "usd" and unit in ("usd million", "usd billion"):
        return f"{sign}${size / (1000 if unit == 'usd million' else 1):,.1f} billion"
    if kind == "crore" and unit == "inr tens of million":
        return f"{sign}₹{size / 1e5:,.2f} lakh crore"
    return ""


def next_release(pattern: str, cadence: str, calendar: list[dict[str, Any]]) -> str:
    hit = next((c for c in calendar if re.search(pattern, c["event"], re.IGNORECASE)), None)
    return f"{datetime.strptime(hit['date'], '%Y-%m-%d'):%d %b}".lstrip("0") if hit else cadence


def te_rows(specs: list[tuple], table: dict[str, dict[str, Any]], calendar: list[dict[str, Any]], today: date) -> list[dict[str, Any]]:
    rows = []
    for rid, group, label, name, kind, producer, max_age, pattern, cadence in specs:
        t = table.get(name) or next((v for k, v in table.items() if k.lower() == name.lower()), None)
        if not t:
            if table:
                word = name.split()[-1]
                print(f"[INFO] Macro table: {label} is not listed as {name!r}; similar: {[k for k in table if word in k]}", file=sys.stderr)
            continue
        month_end = (t["period"].replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        value, previous = (format_value(t[k], kind, t["unit"]) for k in ("last", "previous"))
        if not value or (today - month_end).days > max_age:
            print(f"[INFO] Macro table: {label} skipped ({t['unit']}, {t['period']:%b %Y}).", file=sys.stderr)
            continue
        rows.append({
            "id": rid, "group": GROUPS[group], "label": label, "value": value, "previous": previous,
            "period": f"{t['period']:%b %Y}", "next": next_release(pattern, cadence, calendar),
            "source": f"{producer}, via Trading Economics", "url": TE_BASE + t["path"], "number": t["last"],
        })
    return rows


def parse_nse_valuations(text: str, index_name: str = "Nifty 50") -> dict[str, Any] | None:
    for row in csv.DictReader(io.StringIO(text)):
        if (row.get("Index Name") or "").strip().lower() == index_name.lower():
            try:
                return {
                    "date": datetime.strptime(row["Index Date"].strip(), "%d-%m-%Y").date(),
                    "pe": float(row["P/E"]),
                }
            except (KeyError, ValueError):
                return None
    return None


def fetch_valuation(on_or_before: date) -> tuple[dict[str, Any], str] | None:
    """Nifty 50 valuation on the last trading day up to a date (weekends and holidays have no file)."""
    for back in range(7):
        day = on_or_before - timedelta(days=back)
        if day.weekday() >= 5:
            continue
        url = NSE_CLOSE_URL.format(day)
        try:
            found = parse_nse_valuations(_get(url))
        except requests.HTTPError:
            continue
        if found:
            return found, url
    return None


def parse_fred(text: str) -> list[tuple[date, float]]:
    out = []
    for row in csv.reader(io.StringIO(text)):
        try:
            out.append((datetime.strptime(row[0], "%Y-%m-%d").date(), float(row[1])))
        except (ValueError, IndexError):
            continue  # header row, or a holiday printed as "."
    return out


def _fred_series(series: str, today: date) -> list[tuple[date, float]]:
    return parse_fred(_get(FRED_CSV_URL.format(series, today - timedelta(days=45))))


def _bps(pp: float) -> str:
    return f"{'−' if round(pp * 100) < 0 else ''}{abs(round(pp * 100))} bps"


def market_rows(today: date, valuation: Any, valuation_year_ago: Any, fred: dict[str, Any], in10y: float | None) -> list[dict[str, Any]]:
    """Valuation, curve and credit rows. Spreads are calculated here and say so."""
    rows: list[dict[str, Any]] = []

    def add(rid: str, label: str, value: str, previous: str, day: date, source: str, url: str, number: float) -> None:
        if (today - day).days <= 12:
            rows.append({
                "id": rid, "group": GROUPS[4], "label": label, "value": value, "previous": previous,
                "period": f"{day:%d %b %Y}", "next": "daily", "source": source, "url": url, "number": number,
            })

    if valuation:
        v, url = valuation
        old = valuation_year_ago[0] if valuation_year_ago else None
        add("nifty_pe", "Nifty 50 price-to-earnings", f"{v['pe']:.2f}x", f"{old['pe']:.2f}x a year ago" if old else "", v["date"], "NSE Indices", url, v["pe"])
        if in10y and v["pe"] > 0:
            gap = 100 / v["pe"] - in10y
            add("equity_gap", "Nifty earnings yield minus India 10Y yield", _bps(gap), "", v["date"], "Calculated from NSE and the 10Y yield", url, gap)

    def latest_and_month_ago(series: list[tuple[date, float]]) -> tuple[date, float, float | None] | None:
        if not series:
            return None
        day, value = series[-1]
        older = [x for d, x in series if d <= day - timedelta(days=28)]
        return day, value, older[-1] if older else None

    us2, us10 = dict(fred.get("DGS2") or []), dict(fred.get("DGS10") or [])
    curve = latest_and_month_ago([(d, us10[d] - us2[d]) for d in sorted(us10) if d in us2])
    spread = latest_and_month_ago(fred.get("BAMLH0A0HYM2") or [])
    if in10y and us10:
        day = max(us10)
        add("in_us_10y", "India 10Y minus US 10Y yield", _bps(in10y - us10[day]), "", day, "Calculated from the 10Y yields", "https://fred.stlouisfed.org/series/DGS10", in10y - us10[day])
    if curve:
        add("us_curve", "US yield curve, 10Y minus 2Y", _bps(curve[1]), f"{_bps(curve[2])} a month ago" if curve[2] is not None else "", curve[0], "US Treasury yields, via FRED", "https://fred.stlouisfed.org/series/T10Y2Y", curve[1])
    if spread:
        add("us_hy", "US high-yield credit spread", _bps(spread[1]), f"{_bps(spread[2])} a month ago" if spread[2] is not None else "", spread[0], "ICE BofA, via FRED", "https://fred.stlouisfed.org/series/BAMLH0A0HYM2", spread[1])
    return rows


def fetch_macro_table(
    today: date, market_pulse: list[dict[str, Any]], calendar: list[dict[str, Any]], repo_rate: str, previous_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """All rows that could be fetched, in display order, each marked `new` if its period moved on since the last issue."""
    series = ("DGS2", "DGS10", "BAMLH0A0HYM2")
    jobs = {
        "india": lambda: parse_te_table(_get(f"{TE_BASE}/india/indicators")),
        "us": lambda: parse_te_table(_get(f"{TE_BASE}/united-states/indicators")),
        "china": lambda: parse_te_table(_get(f"{TE_BASE}/china/indicators")),
        "euro": lambda: parse_te_table(_get(f"{TE_BASE}/euro-area/indicators")),
        "valuation": lambda: fetch_valuation(today),
        "valuation_year_ago": lambda: fetch_valuation(today - timedelta(days=365)),
        **{s: (lambda s=s: _fred_series(s, today)) for s in series},
    }
    got: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        for name, future in [(n, pool.submit(job)) for n, job in jobs.items()]:
            try:
                got[name] = future.result()
            except Exception as exc:
                print(f"::warning::Macro table: {name} unavailable ({type(exc).__name__}).")
                got[name] = None

    rows = te_rows(INDIA_ROWS, got["india"] or {}, calendar, today)
    cpi = next((r for r in rows if r["id"] == "in_cpi"), None)
    if cpi and repo_rate:
        real = float(repo_rate.rstrip("%")) - cpi["number"]
        rows.append({
            **cpi, "id": "in_real_rate", "group": GROUPS[2], "label": "Repo rate minus CPI inflation", "value": _bps(real),
            "previous": "", "source": "Calculated from the RBI repo rate and CPI", "number": real,
        })
    in10y = next((m["price"] for m in market_pulse if m["id"] == "in10y"), None)
    rows += market_rows(today, got["valuation"], got["valuation_year_ago"], {s: got[s] for s in series}, in10y)
    for specs, name in ((US_ROWS, "us"), (CHINA_ROWS, "china"), (EURO_ROWS, "euro")):
        rows += te_rows(specs, got[name] or {}, calendar, today)

    before = {r["id"]: r["period"] for r in previous_rows}
    for row in rows:
        row["new"] = row["group"] != GROUPS[4] and row["id"] in before and before[row["id"]] != row["period"]
    rows.sort(key=lambda r: GROUPS.index(r["group"]))
    print(f"[INFO] Macro table: {len(rows)} rows, new since the last issue: {[r['id'] for r in rows if r['new']] or 'none'}")
    return rows


def format_macro_block(rows: list[dict[str, Any]]) -> str:
    """The table as prompt text, which is also what the figure check compares against."""
    lines = []
    for r in rows:
        before = f"; before: {r['previous']}" if r["previous"] else ""
        lines.append(
            f"- {'NEW: ' if r.get('new') else ''}{r['label']}: {r['value']} ({r['period']}{before}; {r['source']}; next: {r['next']})"
        )
    return "\n".join(lines)
