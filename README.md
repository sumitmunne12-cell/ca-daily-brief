# Daily Brief

An automated, **$0/month**, zero-build static web app and daily publishing pipeline delivering a calm, analytical **~18–22 minute (~3,800–4,500 word) daily financial & regulatory briefing** to a permanent GitHub Pages URL — with offline `file://` support.

Covers Indian & global macroeconomics, markets & deals, direct tax & litigation, GST & customs, corporate law/SEBI/IBC/FEMA, accounting/audit/ESG, and real estate.

Uses **Google's direct Gemini API (`GEMINI_API_KEY`)** in RSS-only mode by default (free-tier friendly, no billing required). Live search grounding is opt-in via `ENABLE_SEARCH_GROUNDING=true`, and `OPENROUTER_API_KEY` acts as an optional automatic fallback if all Gemini models fail.

## Project Structure

- `generate_brief.py` — Fetches 8 Yahoo Finance market benchmarks (deduplicating stale/duplicate bars) and 20 official, financial-press, tax, and Google News RSS feeds in parallel. Deduplicates overlapping stories, enriches top public non-paywalled direct releases (`rbi.org.in`, `sebi.gov.in`, `federalreserve.gov`, `taxguru.in`), assigns deterministic `[S#]` citation IDs, generates Part A + Part B with Part A→B coherence context, resolves every `[S#]` tag to its exact publisher URL, and writes the rolling 60-day archive.
- `requirements.txt` — Minimal dependencies (`requests`, `feedparser`).
- `data/index.json` — Lightweight 60-day manifest for fast archive navigation (fetched first on `http:`/`https:`).
- `data/issues/YYYY-MM-DD.json` — Standalone per-day JSON edition containing `meta` (feed health, search mode, citation count, model, market timestamp), `market_pulse`, `markdown`, and grouped `sources` (`cited`, `official`, `other`).
- `data/latest.js` — Single latest issue + manifest exposing `window.CA_BRIEF_LATEST` and `window.CA_BRIEF_INDEX` for offline `file://` fallback.
- `index.html`, `styles.css`, `app.js` — Calm editorial reader (`Source Serif 4` prose + `Inter` UI chrome, light/dark mode with `theme-color` sync, reading progress bar, sticky section nav with scroll fade masks, Prev/Next + archive dropdown, live search across entries/ledger/radar/calendar, grouped sources drawer, print/PDF styles).
- `.github/workflows/daily-brief.yml` — Runs daily at `17 7 * * *` UTC (**12:47 PM IST**) with a backup run at `17 8 * * *` UTC (**1:47 PM IST**), skips duplicate scheduled runs if today's IST issue already exists, uses `fetch-depth: 1`, and rebases before pushing to `main`.

---

## GitHub Pages Setup

1. **Create a free Gemini API key**
   - Go to [Google AI Studio](https://aistudio.google.com/) and click **Get API key** (no billing needed).
   - *(Optional fallback)*: Add `OPENROUTER_API_KEY` if you want automatic fallback when all Gemini models fail.

2. **Push this repository to GitHub**
   - Keep the repository **Public** so GitHub Pages and GitHub Actions stay free.

3. **Configure secrets & optional variables**
   - Open **Settings → Secrets and variables → Actions → New repository secret**:
     - `GEMINI_API_KEY` — your Google AI Studio API key.
     - `OPENROUTER_API_KEY` *(optional)* — fallback key.
   - *(Optional)* Under the **Variables** tab:
     - `GEMINI_MODEL` (default: `gemini-3.8-flash`)
     - `AI_PROVIDER` (`gemini` or `openrouter`)
     - `OPENROUTER_MODEL` (default: `google/gemini-3.8-flash`)
     - `ENABLE_SEARCH_GROUNDING` (default: `false`; set `true` only if billing/quota supports search grounding)

4. **Enable GitHub Pages**
   - Open **Settings → Pages → Build and deployment → Deploy from a branch**.
   - Branch: `main` | Folder: `/ (root)` → click **Save**.

5. **Run your first live briefing**
   - Open **Actions → Daily CA Brief → Run workflow**.
   - Once complete, your permanent URL (`https://<username>.github.io/<repo>/`) serves today's edition and auto-updates daily (~12:47 PM IST, backup 1:47 PM IST).

> **Tip (iPhone):** Open your GitHub Pages URL in Safari → **Share → Add to Home Screen**.

---

## Local Usage

```powershell
pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-api-key-here"
python generate_brief.py
```

Open `index.html` directly in your browser (works offline via `data/latest.js`).

To test market quotes, parallel fetching across all 20 RSS feeds, Google News publisher extraction, deduplication, and body enrichment without calling the AI API:
```powershell
python generate_brief.py --dry-run
```

### Automate locally on Windows (optional)
1. Open **Task Scheduler → Create Basic Task** → name it `CA Daily Brief`.
2. Trigger: **Daily** at **12:47 PM**.
3. Action: **Start a program** → `powershell.exe`
   - Arguments: `-NoProfile -Command "cd 'C:\path\to\ca-daily-brief'; python generate_brief.py"`
   - *(Store `GEMINI_API_KEY` as a User Environment Variable in Windows Settings rather than embedding it in task arguments.)*
