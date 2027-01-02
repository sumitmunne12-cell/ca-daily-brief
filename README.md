# Daily Brief

A calm daily briefing on Indian and global macro, markets, tax, corporate law, accounting and real estate, published to GitHub Pages at no extra cost. One reader, no build step, and it also opens offline from `index.html`.

## How it works

`generate_brief.py` runs in three stages (or all at once with no flag):

1. `--prepare` fetches market quotes, NSE flows, the macro table, regulators' own listings, the press, research feeds, and optionally Exa and Firecrawl. It then **withholds anything stale or already cited**, so the writer cannot repeat it: a cited page for 31 days, and the same headline from any source for 5. The writer also sees the past week's headlines and may return to a story only to say what changed. Stock tips, auction results and routine penalties are filtered out.
   - **Regulators:** RBI, SEBI, NFRA and IBBI releases are read in full, including PDFs. If a regulator redesigns its site, that feed fails loudly in the log and the rest of the run continues.
   - **Headline-only stories:** the weightiest (a Supreme Court ruling before a tribunal order) are looked up through Exa, up to 14 a day, so the brief can cite the article itself.
   - **Refusals:** feeds that refuse a request are retried, and Google News searches fall back to Bing News.
2. `--write` writes the brief in two parts using the first writer that works: **Claude** (your Pro subscription token), then **Gemini** (free tier), then **OpenRouter**. Claude runs as a single completion with no tools, because feed text is untrusted. A draft with missing sections is rejected and the next writer is tried.
3. `--finalize` turns `[S#]` tags into links, checks figures, adds official dates to the calendar, and saves `data/`.

The footer names the writer. If Claude did not write the issue, it also says why, and the Actions run shows a warning.

### `reference.json`: the one file to maintain

It holds the current RBI and Fed policy rates and the official release calendar, because feeds often quote forecasts or old rates as if they were current. Each rate **expires on its next decision date**, after which it is ignored and the run logs a warning. After an RBI or Fed meeting, update `value`, `note`, `as_of`, `next_decision` and `url`. Add calendar rows when new schedules are published (the current ones run to June 2027).

### The numbers and the economics

`macro.py` builds the table: growth, prices, credit, external and fiscal data, valuation and yields, the United States, China and the euro area. Each row shows the latest value, the one before, its period and the next release. Figures come from Trading Economics (which compiles the official releases), NSE and FRED; gaps and spreads are calculated. A row that is out of date, or whose unit changes, is dropped instead of shown. **New** marks a release since the last issue, and the writer must cover it.

"The economics" teaches the one concept behind the lead story, argues the strongest opposing view, and names the data that would prove the story wrong. Concepts from the last 60 issues are not repeated. Those tests are kept for 45 days, so when new data settles one, the brief says which way it went.

### Industries

Three to five stories a day on what changes costs, demand, prices or rules for industries with listed companies, and who is exposed. It never recommends buying or selling. Below them, `macro.py` adds NSE's sector indices (day, month, price to earnings) and futures prices of common raw materials. Weightier stories are read on the publisher's page, because these feeds carry one-line summaries.

Part 1 of the brief covers the economy, markets and industries; part 2 covers tax, law, accounting, real estate, quick hits and the calendar.

### What the figure check means

Every ₹, $, % and bps figure is compared with the text of the source cited beside it. Units must agree and the number must match to the precision printed. Anything else is listed under **Figures to Double-Check**; some will be legitimate calculations. It checks numbers, not reasoning. A repo rate that differs from `reference.json` is shown at the top of the issue.

## Files

- `data/issues/YYYY-MM-DD.json`: one file per issue, kept for 180 days. Everything else in `data/` is derived.
- `data/index.json`, `data/threads.json`, `data/library.json`: archive list, story threads, and the searchable tax, law and accounting library.
- `data/latest.js`: latest issue, index and library for offline use.
- `macro.py`: the macro, valuation and credit table, sector indices and input prices.
- `index.html`, `styles.css`, `app.js`: the reader. The day's lead story and the market table open the page; the other sections follow in full-width bands. The typeface is bundled in `fonts/` (Open Font License), so the page looks the same offline.
- `.github/workflows/daily-brief.yml`: tries every hour because GitHub can start scheduled runs many hours late. The first to start after 12:30 PM IST (12:47 if on time) publishes; the others stop within seconds. Only runs on `main` publish; a run from another branch prints its issue in the run log instead.

`python generate_brief.py --rebuild` regenerates the derived files without network access. Run the tests with `python -m unittest discover tests`.

---

## GitHub Pages Setup

1. **Create a free Gemini API key**
   - Go to [Google AI Studio](https://aistudio.google.com/) and click **Get API key** (no billing needed).
   - *(Optional fallback)*: Add `OPENROUTER_API_KEY` if you want automatic fallback when all Gemini models fail.

2. **Push this repository to GitHub**
   - Keep the repository **Public** so GitHub Pages and GitHub Actions stay free.

3. **Configure secrets & optional variables**
   - Open **Settings → Secrets and variables → Actions → New repository secret**:
     - `CLAUDE_CODE_OAUTH_TOKEN` *(recommended — uses your existing Claude Pro)*: run `claude setup-token` locally once and paste the token.
     - `EXA_API_KEY` *(optional, \$0 free tier)*: free signup at [exa.ai](https://exa.ai/) (\$10/mo free credits).
     - `FIRECRAWL_API_KEY` *(optional, \$0 free tier)*: free signup at [firecrawl.dev](https://firecrawl.dev/) (1,000 free credits/mo).
     - `GEMINI_API_KEY` *(backup/fallback)*: your free Google AI Studio API key.
     - `OPENROUTER_API_KEY` *(optional secondary fallback)*.
   - *(Optional)* Under the **Variables** tab:
     - `CLAUDE_MODEL` (default: `claude-opus-5-6`) and `CLAUDE_EFFORT` (default: `medium`); a lighter model uses less of your weekly limit
     - `GEMINI_MODEL` (default: `gemini-3.8-flash`)
     - `AI_PROVIDER` (`claude`, `gemini` or `openrouter`: tries that writer first)
     - `OPENROUTER_MODEL` (default: `google/gemini-3.8-flash`)
     - `ENABLE_SEARCH_GROUNDING` (default: `false`; set `true` only if billing/quota supports search grounding)

4. **Enable GitHub Pages**
   - Open **Settings → Pages → Build and deployment → Deploy from a branch**.
   - Branch: `main` | Folder: `/ (root)` → click **Save**.

5. **Run your first live briefing**
   - Open **Actions → Daily CA Brief → Run workflow**.
   - Once complete, your permanent URL (`https://<username>.github.io/<repo>/`) serves today's edition and auto-updates each afternoon (from 12:47 PM IST, later if GitHub is running late).

> **Tip (iPhone):** Open your GitHub Pages URL in Safari → **Share → Add to Home Screen**.

---

## Local Usage

```powershell
pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-api-key-here"
python generate_brief.py
```

Open `index.html` directly in your browser (works offline via `data/latest.js`).

To write with a locally installed and signed-in Claude Code instead, set `$env:AI_PROVIDER = "claude"`.

To test fetching and filtering without calling any AI writer:
```powershell
python generate_brief.py --dry-run
```

### Automate locally on Windows (optional)
1. Open **Task Scheduler → Create Basic Task** → name it `CA Daily Brief`.
2. Trigger: **Daily** at **12:47 PM**.
3. Action: **Start a program** → `powershell.exe`
   - Arguments: `-NoProfile -Command "cd 'C:\path\to\ca-daily-brief'; python generate_brief.py"`
   - *(Store `GEMINI_API_KEY` as a User Environment Variable in Windows Settings rather than embedding it in task arguments.)*
