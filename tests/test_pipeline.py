"""Run with: python -m unittest discover tests"""
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_brief as g  # noqa: E402
import macro  # noqa: E402

NOW = datetime(2027, 1, 1, 12, 30, tzinfo=g.IST)
RATES = [{"id": "rbi_repo", "label": "RBI policy repo rate", "value": "6.00%", "note": "raised on 04 Dec 2026"}]
PART_A = "\n".join(
    ["## At a Glance", "## Deep-Dive Spotlight: X", "## The Economics: Y", "## 1. Macro", "## 2. Markets", "## 3. Industries", "word " * 450]
)


def item(title, link="https://example.com/a", summary="", **extra):
    return {"title": title, "link": link, "summary": summary, "sort_ts": NOW.timestamp(), **extra}


def check(body, source, **kw):
    md = f"## 2. Markets\n\n- **Headline (01 Jan 2027 · [ET](https://e.com/1)):**\n  - **Numbers & Context:** {body}"
    sections = [{"items": [item("t", "https://e.com/1", source), item("u", "https://e.com/2", kw.get("other", ""))]}]
    return g.verify_brief_integrity(md, sections, kw.get("market", ""), RATES)


class Verifier(unittest.TestCase):
    def test_units_must_agree(self):
        self.assertEqual(check("Output rose 51%.", "The firm has 51 plants")["traced"], 0)
        self.assertEqual(check("It raised ₹500 crore.", "raised Rs 500 million")["traced"], 0)

    def test_equivalent_units_and_rounding(self):
        self.assertEqual(check("₹1.98 lakh crore", "mobilised Rs 1,98,012 crore")["flags"], [])
        self.assertEqual(check("raised 25 bps", "a 0.25 percentage point hike")["flags"], [])
        self.assertEqual(check("raised 25 bps", "a 25-basis-point hike")["flags"], [])
        self.assertEqual(check("₹444 crore", "Zepto raises ₹444 Cr")["flags"], [])

    def test_near_miss_is_flagged(self):
        self.assertEqual(len(check("yield at 5.20%", "yield at 5.15%")["flags"]), 1)

    def test_factor_of_ten_and_other_source(self):
        self.assertIn("factor of ten", check("₹4.2 lakh crore", "₹42,000 crore")["flags"][0]["issue"])
        self.assertIn("different source", check("up 12%", "nothing", other="up 12%")["flags"][0]["issue"])

    def test_market_snapshot_and_tables_count_as_sources(self):
        self.assertEqual(check("yield up 14 bps to 5.20%", "", market="US 10Y: 5.20% (+14 bps 1D)")["flags"], [])
        self.assertEqual(check("₹1,234 crore", "| Bank (₹ crore) | 1,234 |")["flags"], [])

    def test_invented_notification_number(self):
        self.assertEqual(check("Notification No. 41/2026-Customs", "Notification No. 41/2026-Customs")["flags"], [])
        self.assertEqual(check("Notification No. 99/2026-Customs", "customs cut")["flags"][0]["figure"], "No. 99/2026")

    def test_hypothetical_example_amounts_are_not_flagged(self):
        def flags(intro):
            md = f"## The Economics: X\n\n### The Idea\n{intro} factory sells for ₹100 and prices rise 9.9%."
            return [f["figure"] for f in g.verify_brief_integrity(md, [{"items": [item("t")]}], "", RATES)["flags"]]
        self.assertEqual(flags("A hypothetical"), ["9.9%"])
        self.assertEqual(flags("One"), ["₹100", "9.9%"])

    def test_repo_rate_conflict(self):
        self.assertEqual(len(g.find_rate_conflicts("RBI to keep its policy repo rate at 6.25%.", RATES)), 1)
        self.assertEqual(g.find_rate_conflicts("The repo rate is 6.00% after a 50 bps rise.", RATES), [])
        self.assertEqual(g.find_rate_conflicts("It puts the repo rate at 6.25%, but the current rate is 6.00%.", RATES), [])
        self.assertEqual(g.find_rate_conflicts("A variable rate repo cleared at 6.05%; an overnight repo at 6.02%.", RATES), [])
        self.assertEqual(g.find_rate_conflicts("CPI is 6.17%. HSBC forecasts growth of 7% and a repo rate pausing at 6.25%.", RATES), [])
        self.assertEqual(len(g.find_rate_conflicts("CPI near 6.0%, with the repo rate at 6.25%.", RATES)), 1)


class Inputs(unittest.TestCase):
    ISSUE = {
        "date_key": "2026-12-31",
        "sources": [
            {"group": "cited", "url": "https://e.com/old", "title": "JD.com selling China sheds to REIT for data centre"},
            {"group": "cited", "url": "https://e.com/fx", "title": "Rupee falls 12 paise to 93.46 against US dollar at close"},
            {"group": "other", "url": "https://e.com/unused", "title": "An uncited headline nobody used yesterday"},
        ],
    }

    def kept(self, *items):
        return [i["title"] for i in g.drop_stale_and_covered(list(items), [self.ISSUE], NOW)[0]]

    def test_drops_cited_url_and_same_story_elsewhere(self):
        self.assertEqual(self.kept(item("Reworded", "https://www.e.com/old?utm_source=x")), [])
        self.assertEqual(self.kept(item("JD.com selling China sheds to REIT for data centre", "https://f.com/1")), [])

    def test_repeat_windows(self):
        def issue(day, url="https://rbi.in/old", title="Weekly Statistical Supplement Extract"):
            return {"date_key": day, "sources": [{"group": "cited", "url": url, "title": title}]}

        def kept(day, **it):
            return len(g.drop_stale_and_covered([item(**it)], [issue(day)], NOW)[0])

        same_page = {"title": "Reworded circular", "link": "https://rbi.in/old", "max_age_days": 30}
        next_week = {"title": "Weekly Statistical Supplement Extract", "link": "https://rbi.in/new"}
        self.assertEqual(kept("2026-12-02", **same_page), 0)  # 30 days later: still the same page
        self.assertEqual(kept("2026-11-30", **same_page), 1)
        self.assertEqual(kept("2026-12-28", **next_week), 0)  # the same story from another outlet
        self.assertEqual(kept("2026-12-26", **next_week), 1)  # this week's release under last week's title
        longest = max(f.get("max_age_days") or 0 for f in g.RSS_FEEDS)
        self.assertGreater(g.REPEAT_SOURCE_DAYS, max(longest, g.MAX_OFFICIAL_ITEM_AGE_DAYS))
        self.assertGreater(g.REPEAT_TITLE_DAYS, g.MAX_ITEM_AGE_DAYS)

    def test_writer_is_told_about_quick_hits_too(self):
        md = "## 1. Macro\n\n- **December GST collections rise 24% (01 Jan 2027 · [PIB](https://e.com/1)):**\n  - **Numbers & Context:** x\n\n## Quick Hits Radar\n\n- **Company filings:** The MCA extended the AOC-4 deadline (30 Dec 2026 · [TaxGuru](https://e.com/2)).\n"
        got = " | ".join(g.recent_headlines_from([{"date_key": "2027-01-01", "markdown": md}]))
        self.assertIn("December GST collections rise 24%", got)
        self.assertIn("AOC-4", got)

    def test_keeps_new_numbers_and_uncited(self):
        self.assertEqual(len(self.kept(item("Rupee falls 44 paise to 93.90 against US dollar at close", "https://f.com/2"))), 1)
        self.assertEqual(len(self.kept(item("An uncited headline nobody used yesterday", "https://e.com/unused"))), 1)

    def test_age_limit_is_longer_for_official(self):
        old = {"sort_ts": NOW.timestamp() - 5 * 86_400}
        self.assertEqual(self.kept(item("Press", **{}) | old, item("RBI", "https://r.in/1", is_official=True) | old), ["RBI"])

    def test_live_quote_is_not_a_close(self):
        ts = int(NOW.timestamp())
        meta = {"regularMarketPrice": 25310.85, "regularMarketTime": ts, "regularMarketPreviousClose": 25309.9,
                "exchangeTimezoneName": "Asia/Kolkata", "currentTradingPeriod": {"regular": {"start": ts - 11_700, "end": ts + 10_800}}}
        payload = {"chart": {"result": [{"meta": meta, "timestamp": [ts], "indicators": {"quote": [{"close": [25310.85]}]}}]}}
        spec = g.MARKET_SYMBOLS[0]
        self.assertEqual(g.parse_yahoo_chart_payload(payload, spec, ts)["session"], "live")
        self.assertEqual(g.parse_yahoo_chart_payload(payload, spec, ts + 20_000)["session"], "close")
        series = g.parse_yahoo_chart_payload(payload, spec, ts)["series"]
        self.assertEqual(series[-1], g.parse_yahoo_chart_payload(payload, spec, ts)["price"])
        self.assertLessEqual(len(series), 30)

    def test_yields_are_given_in_bps(self):
        row = {"label": "US 10Y", "price": 5.2, "change": 0.14, "change_pct": 2.85, "prefix": "", "suffix": "%"}
        block = g.format_market_block([row])
        self.assertIn("+14 bps", block)
        self.assertNotIn("2.85", block)
        brent = {"label": "Brent", "price": 90.26, "change": 3.23, "change_pct": 3.71, "prefix": "$", "suffix": "", "range_low": 87.03, "range_high": 93.9}
        self.assertEqual(check("below its high of $93.90", "", market=g.format_market_block([brent]))["flags"], [])

    def test_reference_rate_expires_on_decision_day(self):
        repo = [r["id"] for r in g.load_reference("2027-02-04")["rates"]]
        self.assertIn("rbi_repo", repo)
        self.assertNotIn("rbi_repo", [r["id"] for r in g.load_reference("2027-02-05")["rates"]])


class Listings(unittest.TestCase):
    RBI = ('''<span aria-hidden="true" class="card__date"> December 31, 2026 </span><!----><a x class="card__link" href="/press-releases/data-invisibles-645758">'''
           '''<span class="sr-only">December 31, 2026, </span><span>Data on Invisibles for Second Quarter <span aria-hidden="true">(</span><span aria-hidden="true">July-September</span>'''
           '''<span class="sr-only">July <span class="to"></span> September</span><span aria-hidden="true">)</span></span></a>''')
    SEBI = ('''<tr><td>Dec 24, 2026</td><td><a href="https://www.sebi.gov.in/reports-and-statistics/reports/dec-2026/paper_1.html" title="Paper.<a href='https://x/y'> Click here </a>" class="points">'''
            ''' Consultation paper on trading window closure.<a href='https://x/y'> Click here to provide your comments </a></a></tr>''')

    def test_rbi_and_sebi_listings(self):
        rbi = g.parse_listing(self.RBI, "https://www.rbi.org.in/press-releases", r"/press-releases/[\w-]+-\d{5,}$")
        self.assertEqual([(e["title"], e["published_parsed"][:3]) for e in rbi],
                         [("Data on Invisibles for Second Quarter (July-September)", (2026, 12, 31))])
        self.assertEqual(rbi[0]["link"], "https://www.rbi.org.in/press-releases/data-invisibles-645758")
        sebi = g.parse_listing(self.SEBI, "https://www.sebi.gov.in/", r"/reports/.+\.html$")
        self.assertEqual([(e["title"], e["published_parsed"][:3]) for e in sebi],
                         [("Consultation paper on trading window closure", (2026, 12, 24))])

    def test_ibbi_date_is_inside_the_link(self):
        page = "".join(
            f'<li><a class="snd" href="/uploads/legalframwork/{h}.pdf" download><span><b> {d} </b></span> {t}</a></li>'
            for h, d, t in (("3220a", "30th December, 2026", "Extension of time for filing Forms"), ("9b30b", "1st October, 2026", "Fifth Amendment Regulations"))
        )
        got = g.parse_listing(page, "https://ibbi.gov.in/", r"/uploads/legalframwork/[0-9a-f]+\.pdf$")
        self.assertEqual([(e["title"], e["published_parsed"][:3]) for e in got],
                         [("Extension of time for filing Forms", (2026, 12, 30)), ("Fifth Amendment Regulations", (2026, 10, 1))])

    def test_noise_and_routine_filters(self):
        for title in ("Stock to buy in 2027: Brokerage gives a buy rating", "Jeena Sikho Lifecare shares surge 38% in 2 days", "Dixon share price target: How to trade"):
            self.assertTrue(g.NOISE_TITLE_PAT.search(title), title)
        for title in ("India bonds extend losses into 2027, track US Treasury yields", "Zepto raises ₹444 crore from existing backers", "Supreme Court on taxation of shares in amalgamation"):
            self.assertFalse(g.NOISE_TITLE_PAT.search(title), title)
        self.assertTrue(g.ROUTINE_RELEASE_PAT.search("Money Market Operations as on December 31, 2026"))
        self.assertFalse(g.ROUTINE_RELEASE_PAT.search("Review of Ways and Means Advances to State Governments"))

    def test_full_text_must_be_the_same_story(self):
        title = "Gross GST collections rise 24% to ₹2.16 lakh crore in December"
        self.assertTrue(g.matches_headline(title, "GST collections up in December", "Gross GST collections rise 24% to Rs 2.16 lakh crore."))
        self.assertFalse(g.matches_headline(title, "GST collections in November", "Gross GST collections rise 27.2% to Rs 2.16 lakh crore in November, December data due."))

    def test_bing_fallback(self):
        url = g.bing_news_url("https://news.google.com/rss/search?q=(CBDT+OR+%22Income+Tax%22)+India+when:3d&hl=en-IN")
        self.assertIn("q=%28CBDT+OR+%22Income+Tax%22%29+India&", url)
        self.assertEqual(g.unwrap_bing_link("http://www.bing.com/news/apiclick.aspx?ref=x&url=https%3a%2f%2fa.in%2fb&c=1"), "https://a.in/b")
        self.assertEqual(g.unwrap_bing_link("https://a.in/b"), "https://a.in/b")


    def test_importance_beats_position_in_a_long_feed(self):
        titles = [f"ITAT order number {i} on section 68" for i in range(20)] + ["Dividends from Malaysia not taxable in India: Supreme Court"]
        rss = "<rss><channel>" + "".join(f"<item><title>{t}</title><link>https://e.com/{i}</link></item>" for i, t in enumerate(titles)) + "</channel></rss>"
        feed = {"name": "X", "url": "https://e.com/feed", "region": "India", "pillar": "direct_tax", "limit": 3}
        reply = mock.Mock(status_code=200, content=rss.encode(), url="https://e.com/feed")
        with mock.patch.object(g.requests, "get", return_value=reply):
            got = g._fetch_single_feed(0, feed)["items"]
        self.assertEqual(len(got), 3)
        self.assertIn("Supreme Court", got[0]["title"])

    def test_rule_changes_are_checked_first(self):
        for title in ("CBDT amends Income-tax Rules to exempt pre-2017 investments", "GAAR not to apply to older investments", "MCA notifies Companies (Accounts) Amendment Rules"):
            self.assertTrue(g.MUST_COVER_PAT.search(title), title)
        for title in ("CBDT chairman takes charge", "MCA Recruitment 2026: 18 posts", "How to read Rule 37BA"):
            self.assertFalse(g.MUST_COVER_PAT.search(title), title)
        self.assertGreater(g.headline_weight("CBDT Amends Rule 75 - Additional Safeguards To Claim Tax Treaty Benefits"), g.headline_weight("Gujarat High Court on reassessment"))
        self.assertTrue(g.NOISE_TITLE_PAT.search("CBDT Notification No. 170/2026: Section 10(46) Exemption for Maharashtra State CET Cell"))

    def test_listing_page_without_links_is_read_again(self):
        today = datetime.now(g.IST)
        page = f'<a href="/uploads/legalframwork/3220a.pdf">{today.day}th {today:%B}, {today.year} Extension of time for filing Forms</a>'
        feed = next(f for f in g.RSS_FEEDS if f["name"].startswith("IBBI"))
        replies = [mock.Mock(status_code=200, text=t, url=feed["url"]) for t in ("<html></html>", page)]
        with mock.patch.object(g.requests, "get", side_effect=replies) as get, mock.patch.object(g.time, "sleep"):
            self.assertEqual(len(g._fetch_single_feed(0, feed)["items"]), 1)
        self.assertRegex(get.call_args[0][0], r"^https://ibbi\.gov\.in/\?t=\d+$")  # a cached empty copy would come back otherwise

    def test_full_text_lookups_go_to_rules_not_people_or_repeats(self):
        titles = ["Sunil Kumar Singh takes charge as CBDT chairman", "MCA extends AOC-4 filing deadline to 31 January 2027", "MCA Extends AOC-4 Filing Deadline for FY 2025-26 to 31 January 2027",
                  "CBDT Amends Rule 75 - Additional Safeguards To Claim Tax Treaty Benefits"]
        asked = []
        reply = mock.Mock(json=lambda: {"results": []})
        with mock.patch.object(g, "FULL_TEXT_LOOKUPS", 2), mock.patch.object(g.requests, "post", side_effect=lambda *a, **k: (asked.append(k["json"]["query"]), reply)[1]):
            g.find_full_text([item(t, f"https://news.google.com/{i}") for i, t in enumerate(titles)], "key", NOW)
        self.assertEqual(sorted(asked), sorted([titles[3], titles[1]]))

    def test_refused_feed_falls_back_to_news_search(self):
        rss = b"<rss><channel><item><title>ITAT Delhi on Section 69A - TaxGuru</title><link>https://news.google.com/x</link></item></channel></rss>"
        refused = mock.Mock(status_code=415, raise_for_status=mock.Mock(side_effect=g.requests.HTTPError("415")))
        feed = next(f for f in g.RSS_FEEDS if f["url"] == "https://taxguru.in/feed/")
        with mock.patch.object(g.requests, "get", side_effect=lambda url, **k: refused if "taxguru.in/feed" in url else mock.Mock(status_code=200, content=rss, url=url)), \
             mock.patch.object(g.time, "sleep"):
            got = g._fetch_single_feed(0, feed)
        self.assertEqual(len(got["items"]), 1)

    def test_old_weighty_entries_do_not_crowd_out_fresh_ones(self):
        import email.utils, time
        def entry(title, days):
            return f"<item><title>{title}</title><link>https://e.com/{days}</link><pubDate>{email.utils.formatdate(time.time() - days * 86_400)}</pubDate></item>"
        rss = "<rss><channel>" + entry("India raises import duty on steel", 30) + entry("India extends anti-dumping duty on copper", 20) + entry("Cement makers add plants in Gujarat", 1) + "</channel></rss>"
        feed = {"name": "X", "url": "https://e.com/feed", "region": "India", "pillar": "industry", "limit": 2}
        with mock.patch.object(g.requests, "get", return_value=mock.Mock(status_code=200, content=rss.encode(), url="u")):
            self.assertEqual([i["title"] for i in g._fetch_single_feed(0, feed)["items"]], ["Cement makers add plants in Gujarat"])

    def test_supreme_court_ruling_is_named_in_the_prompt(self):
        court = {**item("Dividends from Malaysia Not Taxable in India - Supreme Court"), "source_id": "S7"}
        secs = [{"pillar": "direct_tax", "group": "A", "items": [court, {**item("ITAT order"), "source_id": "S8"}]}]
        self.assertIn("[S7]", g.format_must_cover(secs, "A"))
        self.assertNotIn("[S8]", g.format_must_cover(secs, "A"))
        self.assertEqual(g.format_must_cover(secs, "B"), "")

    def test_refusal_is_retried(self):
        rss = b"<rss><channel><item><title>India growth data released today</title><link>https://e.com/1</link></item></channel></rss>"
        replies = [mock.Mock(status_code=415), mock.Mock(status_code=200, content=rss, url="u")]
        with mock.patch.object(g.requests, "get", side_effect=replies), mock.patch.object(g.time, "sleep"):
            self.assertEqual(len(g._fetch_single_feed(0, {"name": "X", "url": "https://e.com/f", "region": "India"})["items"]), 1)


class MacroTable(unittest.TestCase):
    PAGE = "".join(
        f"<tr><td><a href='/india/{p}'> {n} </a></td><td>{a}</td><td>{b}</td><td>1</td><td><span>-1</span></td><td>{u} </td><td>{d}</td></tr>"
        for p, n, a, b, u, d in [
            ("inflation-cpi", "Inflation Rate", "6.17", "6.09", "percent", "Nov/26"),
            ("industrial-production", "Industrial Production", "2.8", "14.2", "percent", "Jun/26"),
            ("balance-of-trade", "Balance of Trade", "-49.63", "-39.88", "USD Billion", "Nov/26"),
            ("government-budget-value", "Government Budget Value", "-1071399", "-954370", "INR Tens of Million", "Nov/26"),
            ("loan-growth", "Loan Growth", "19.5", "20.3", "INR Billion", "Dec/26"),
        ])

    def rows(self):
        calendar = [{"date": "2027-01-12", "event": "India CPI for December 2026"}]
        return {r["id"]: r for r in macro.te_rows(macro.INDIA_ROWS, macro.parse_te_table(self.PAGE), calendar, NOW.date())}

    def test_units_periods_and_next_release(self):
        rows = self.rows()
        self.assertEqual((rows["in_cpi"]["value"], rows["in_cpi"]["previous"], rows["in_cpi"]["period"], rows["in_cpi"]["next"]),
                         ("6.17%", "6.09%", "Nov 2026", "12 Jan"))
        self.assertEqual(rows["in_trade"]["value"], "−$49.6 billion")
        self.assertEqual(rows["in_fiscal"]["value"], "−₹10.71 lakh crore")
        self.assertEqual(macro.format_value(4.0, "pct", "percent"), "4.0%")

    def test_old_figures_and_changed_units_are_dropped(self):
        rows = self.rows()
        self.assertNotIn("in_iip", rows)  # June figure in January
        self.assertNotIn("in_credit", rows)  # unit is no longer percent

    def test_figures_in_the_table_count_as_sourced(self):
        block = macro.format_macro_block(list(self.rows().values()))
        self.assertEqual(check("CPI at 6.17% and a gap of ₹10.71 lakh crore", "", market=block)["flags"], [])
        self.assertEqual(len(check("CPI at 6.71%", "", market=block)["flags"]), 1)

    def test_valuation_and_spreads(self):
        csv_text = "Index Name,Index Date,P/E,P/B,Div Yield\nNifty 50,31-12-2026,20.65,3.11,1.35\n"
        today = macro.parse_nse_valuations(csv_text)
        fred = {"DGS2": macro.parse_fred("d,v\n2026-12-01,4.70\n2026-12-30,4.83"), "DGS10": macro.parse_fred("d,v\n2026-12-01,4.91\n2026-12-25,.\n2026-12-30,5.06")}
        rows = {r["id"]: r for r in macro.market_rows(NOW.date(), (today, "u"), None, fred, 7.33)}
        self.assertEqual(rows["equity_gap"]["value"], "−249 bps")
        self.assertEqual((rows["us_curve"]["value"], rows["us_curve"]["previous"]), ("23 bps", "21 bps a month ago"))
        self.assertEqual(rows["in_us_10y"]["value"], "227 bps")


class Industries(unittest.TestCase):
    HEAD = "Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,Points Change,Change(%),Volume,Turnover (Rs. Cr.),P/E,P/B,Div Yield\n"

    def test_sector_rows(self):
        now = macro.parse_nse_sectors(self.HEAD + "Nifty 50,01-01-2027,1,1,1,25000,1,-.14,1,1,20.65,3,1\nNifty IT,01-01-2027,1,1,1,31888.05,-209,-.65,1,1,19.45,5,3\nNifty Auto,01-01-2027,-,-,-,28273.25,143,.51,1,1,-,4,1\n")
        old = macro.parse_nse_sectors(self.HEAD + "Nifty IT,02-12-2026,1,1,1,30000,1,.1,1,1,18,5,3\n")
        rows = macro.sector_rows(now, old)
        self.assertEqual([r["label"] for r in rows], ["Autos", "IT", "Nifty 50"])
        self.assertEqual((rows[1]["day"], rows[1]["month"], rows[1]["pe"], rows[0]["pe"]), (-0.65, 6.3, 19.45, None))
        block = macro.format_industry_block({"sectors": {"date": "01 Jan 2027", "rows": rows}, "inputs": []})
        self.assertIn("IT (Nifty IT), close of 01 Jan 2027: -0.65% on the day, +6.3% in a month, P/E 19.4x", block.replace("19.5x", "19.4x"))

    def test_input_price_ignores_gaps_and_stale_quotes(self):
        day, stamp = 86_400, int(NOW.timestamp())
        def chart(end):
            return {"chart": {"result": [{"timestamp": [end - i * day for i in range(11, -1, -1)], "indicators": {"quote": [{"close": [100.0] + [110.0] * 9 + [None, 121.0]}]}}]}}
        got = macro.parse_input_price(chart(stamp), NOW.date())
        self.assertEqual((got["price"], got["day"], got["month"]), (121.0, 10.0, 21.0))
        self.assertIsNone(macro.parse_input_price(chart(stamp - 20 * day), NOW.date()))

    def test_price_text(self):
        self.assertEqual(macro.price_text(2608.4, "$/tonne", 0), "$2,608/tonne")
        self.assertEqual(macro.price_text(84.31, "US cents/lb", 1), "84.3 US cents/lb")

    def test_earlier_tests_are_collected(self):
        issue = {"date_key": "2026-12-20", "spotlight_title": "Oil", "markdown": "## The Economics: X\n### What Would Prove It Wrong\n- **CPI:** below 6%.\n\n## 1. Macro\n- other"}
        self.assertEqual(g.earlier_tests([issue, {**issue, "date_key": "2026-10-01"}], "2027-01-01"), ['[2026-12-20, on "Oil"] CPI: below 6%.'])

    def test_impact_outranks_routine_company_news(self):
        ranked = sorted(["NTPC appoints new CFO", "Tata Motors December sales rise 18%", "India imposes anti-dumping duty on steel"], key=lambda t: -g.headline_weight(t))
        self.assertEqual(ranked[0], "India imposes anti-dumping duty on steel")
        self.assertEqual(ranked[-1], "NTPC appoints new CFO")
        self.assertEqual(g.headline_weight("Supreme Court on appointment of arbitrators under Section 11"), 4)


class Output(unittest.TestCase):
    def test_calendar_merges_sorts_and_drops_past(self):
        md = "x\n\n## Upcoming Dates & Macro Calendar\n\n| Date | B | E | W |\n| :--- | :--- | :--- | :--- |\n| 01 Jan 2027 | a | today | |\n| 15 Jan 2027 | b | later | |"
        event = {"date": "2027-01-12", "body": "India", "event": "CPI", "why": "w", "publisher": "MoSPI", "url": "https://m.in"}
        out = g.merge_calendar(md, [event], "2027-01-01")
        self.assertNotIn("today", out)
        self.assertLess(out.index("12 Jan 2027"), out.index("15 Jan 2027"))

    def test_glance_rows_from_part_b_join_part_a(self):
        head = "## At a Glance\n\n| P | D |\n|---|---|\n"
        merged = g.merge_glance(head + "| Macro | x |\n\n## 1. Macro\nm", head + "| Real Estate | y |\n\n## 5. Law\nl")
        out = g.sanitize_markdown(merged)
        self.assertEqual(out.count("## At a Glance"), 1)
        self.assertIn("| Macro | x |\n| Real Estate | y |\n\n## 1. Macro", out)
        self.assertIn("## 5. Law", out)

    def test_library_classification(self):
        self.assertEqual(g._classify_lib_entry("US sets 15% tariff on refined copper, affecting procurement", "Radar")[:2], ([], []))
        self.assertEqual(g._classify_lib_entry("SC on warranty provisions under Section 37", "3. Direct Tax & Litigation")[:2],
                         (["Supreme Court"], ["Income-tax Act"]))
        # The numbering moved when Industries was added; both must work.
        self.assertEqual(g._classify_lib_entry("Loan waiver is not income", "4. Direct Tax & Litigation")[1], ["Income-tax Act"])
        self.assertEqual(g._classify_lib_entry("Steel mills cut output", "3. Industries & Companies")[:2], ([], []))
        self.assertEqual(g._classify_lib_entry("MCA extends AOC-4 deadline", "5. Corporate Law, SEBI, IBC & FEMA")[:2],
                         (["MCA"], ["Companies Act / MCA"]))

    def test_truncated_draft_is_rejected(self):
        self.assertEqual(g.part_problem(PART_A, "A"), "")
        self.assertIn("3.", g.part_problem(PART_A.replace("## 3. Industries", ""), "A"))


class Writers(unittest.TestCase):
    ENV = {"CLAUDE_CODE_OAUTH_TOKEN": "t", "GEMINI_API_KEY": "k", "OPENROUTER_API_KEY": "", "AI_PROVIDER": ""}

    def meta(self):
        return {"models": [], "providers": [], "web_sources": [], "failures": [], "exhausted": []}

    def claude(self, **reply):
        done = subprocess.CompletedProcess([], 0, json.dumps(reply), "")
        return mock.patch.multiple(g, shutil=mock.Mock(which=lambda _: "/bin/claude")), mock.patch.object(g.subprocess, "run", return_value=done)

    def test_claude_gets_no_tools_and_no_other_keys(self):
        which, run = self.claude(result="Sure, here it is:\n" + PART_A)
        meta = self.meta()
        with mock.patch.dict(os.environ, self.ENV), which, run as called:
            text = g.write_part("A", "prompt", meta)
        self.assertTrue(text.startswith("## At a Glance"))
        self.assertEqual(meta["providers"], ["claude"])
        args, kwargs = called.call_args
        self.assertEqual(args[0][args[0].index("--tools") + 1], "")
        self.assertNotIn("GEMINI_API_KEY", kwargs["env"])

    def test_limit_falls_back_and_is_not_retried(self):
        which, run = self.claude(is_error=True, result="You've hit your weekly limit")
        meta = self.meta()
        with mock.patch.dict(os.environ, self.ENV), which, run as called, \
                mock.patch.object(g, "call_gemini_pass", return_value=(PART_A, [], "gemini-x")):
            g.write_part("A", "p", meta)
            g.write_part("A", "p", meta)
        self.assertEqual(called.call_count, 1)
        self.assertEqual(meta["providers"], ["gemini", "gemini"])
        self.assertIn("weekly limit", meta["failures"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
