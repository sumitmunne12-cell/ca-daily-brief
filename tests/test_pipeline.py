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

NOW = datetime(2027, 1, 1, 12, 30, tzinfo=g.IST)
RATES = [{"id": "rbi_repo", "label": "RBI policy repo rate", "value": "6.00%", "note": "raised on 04 Dec 2026"}]
PART_A = "\n".join(
    ["## At a Glance", "## Deep-Dive Spotlight: X", "## 1. Macro", "## 2. Markets", "## 3. Tax", "## 4. GST", "word " * 450]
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

    def test_repo_rate_conflict(self):
        self.assertEqual(len(g.find_rate_conflicts("RBI to keep its policy repo rate at 6.25%.", RATES)), 1)
        self.assertEqual(g.find_rate_conflicts("The repo rate is 6.00% after a 50 bps rise.", RATES), [])
        self.assertEqual(g.find_rate_conflicts("It puts the repo rate at 6.25%, but the current rate is 6.00%.", RATES), [])
        self.assertEqual(g.find_rate_conflicts("A variable rate repo cleared at 6.05%; an overnight repo at 6.02%.", RATES), [])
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
        self.assertEqual(g._classify_lib_entry("MCA extends AOC-4 deadline", "5. Corporate Law, SEBI, IBC & FEMA")[:2],
                         (["MCA"], ["Companies Act / MCA"]))

    def test_truncated_draft_is_rejected(self):
        self.assertEqual(g.part_problem(PART_A, "A"), "")
        self.assertIn("4.", g.part_problem(PART_A.replace("## 4. GST", ""), "A"))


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
