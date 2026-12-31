# CA Daily Brief

An automated, zero-build static web app and daily publishing pipeline that delivers a **10-minute analytical Chartered Accountant briefing** every day at **1:00 PM IST** to a single permanent URL on GitHub Pages — and also works offline on Windows (`file://`).

Uses **Google's direct Gemini API (`GEMINI_API_KEY`)** with Google Search grounding by default (free-tier friendly), with optional OpenRouter (`OPENROUTER_API_KEY`) fallback.

## Project Structure

- `generate_brief.py` — Fetches RBI, SEBI, and US Federal Reserve RSS feeds, runs Gemini API with Google Search grounding (or optional OpenRouter), and updates the rolling 60-day archive.
- `requirements.txt` — Minimal dependencies (`requests`, `feedparser`).
- `data/issues.json` & `data/issues.js` — Rolling 60-day archive (newest first). `issues.js` exposes `window.CA_BRIEF_ISSUES` so `index.html` works directly via `file://` without CORS errors.
- `index.html`, `styles.css`, `app.js` — Editorial single-page reader dashboard (dark/light mode, reading progress bar, quick-jump pillar nav, issue archive dropdown, live keyword filter, print/PDF stylesheet, iOS Add-to-Home-Screen tags).
- `.github/workflows/daily-brief.yml` — Runs daily at `07:30 UTC` (**1:00 PM IST**) + manual `workflow_dispatch`, committing updated `data/` files back to `main`.

---

## 5-Minute GitHub Pages Setup (Recommended)

1. **Create a free Gemini API key**
   - Go to [Google AI Studio](https://aistudio.google.com/) and click **Get API key**.
   - *(Optional alternative)*: You can instead use an OpenRouter key (`OPENROUTER_API_KEY`).

2. **Push this repository to GitHub**
   - Make the repository **Public** so GitHub Pages and GitHub Actions stay free.

3. **Add your secret**
   - Open **Settings → Secrets and variables → Actions → New repository secret**.
   - Name: `GEMINI_API_KEY`
   - Value: your Google AI Studio API key.
   - *(Optional)*: Add repository **Variables** under the **Variables** tab if you want to override defaults:
     - `GEMINI_MODEL` (default: `gemini-3.8-flash`)
     - `AI_PROVIDER` (`gemini` or `openrouter`)
     - `OPENROUTER_MODEL` (default: `google/gemini-3.8-flash`)

4. **Enable GitHub Pages**
   - Open **Settings → Pages**.
   - Under **Build and deployment**, select **Deploy from a branch**.
   - Branch: `main` | Folder: `/ (root)` → click **Save**.

5. **Run your first live briefing**
   - Open the **Actions** tab → select **Daily CA Brief** → click **Run workflow**.
   - Once complete (~1–2 minutes), your permanent URL (`https://<username>.github.io/<repo>/`) will display today's live issue and auto-update every day at 1:00 PM IST.

> **Tip (iPhone):** Open your GitHub Pages URL in Safari → **Share → Add to Home Screen** for an app-like daily reader.

---

## Local Usage & Windows Task Scheduler (Optional)

### Run locally
```powershell
pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-api-key-here"
python generate_brief.py
```

Open `index.html` directly in your browser (works offline via `data/issues.js`).

To test RSS fetching without calling the API:
```powershell
python generate_brief.py --dry-run
```

### Automate locally on Windows (if not using GitHub Actions)
1. Open **Task Scheduler** → **Create Basic Task** → name it `CA Daily Brief`.
2. Trigger: **Daily** at **1:00 PM**.
3. Action: **Start a program**
   - Program/script: `powershell.exe`
   - Add arguments:
     `-NoProfile -Command "$env:GEMINI_API_KEY='YOUR_KEY'; cd 'C:\path\to\ca-daily-brief'; python generate_brief.py"`
   - *(Better: store `GEMINI_API_KEY` as a User Environment Variable in Windows Settings instead of putting it in the command line.)*
