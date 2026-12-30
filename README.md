# MapleRecall

Free, offline-ready **Canadian Citizenship Test** prep app built strictly around *Discover Canada: The Rights and Responsibilities of Citizenship*. Zero external frameworks, zero CDNs, zero subscriptions.

## Features

- **306 verified *Discover Canada* questions** (251 MCQ + 55 True/False) balanced across all 10 chapters
- **10 interactive Study Guide chapters** with 38 multi-type quick checks, 4 inline SVG diagrams, live keyword search, inline keyword highlighter, and offline read-aloud (`speechSynthesis`)
- **Dynamic regional support** for all 13 provinces and territories
- **Spaced Review & Flashcards** powered by an FSRS-style Difficulty–Stability–Retrievability scheduler, confidence calibration, and **Starred Watchlist**
- **Realistic Mock Exam & Proctored Final Exam** (17 general + 3 regional questions, 45-min timer, 15/20 pass mark, fullscreen + 3-strike focus guard, optional local-only webcam preview, and printable Readiness Seal)
- **Pass 3× in a Row** readiness tracker & **30d / 14d / 4d** invite-window pace presets
- **Mastery Map:** per-skill levels (Familiar / Proficient / Mastered) from attempts accuracy + live FSRS recall, with decay — Mastered drops back to Refresh when recall falls under 85%
- **Coach Report:** a shareable one-page report (readiness, stuck skills with reasons, decaying skills, exam history, study habit, suggested focus) the learner can print or copy — no coach account, nothing leaves the device unless the learner shares it
- **Dedicated Pages:** Landing, Home, Progress (KPIs), Review, Exam, Cards, Guide, Tools (**1,095-Day Physical Presence Calculator** & IRCC Test-Day Hub), and Research
- **Installable PWA:** Includes `manifest.json` and offline-first `sw.js`

**Release rule:** bump `CACHE_NAME` in `sw.js` on every release (maplerecall-v4, v5, ...) — that bump is what frees returning users from a stale cached page.

**Single source of truth:** `index.html` is the whole app. `canadian_citizenship_prep.html` is only a redirect to it (kept so old links and installs keep working) — never edit it as a copy.

## Quick Start (Local)

Open `index.html` directly in any modern browser—or serve it locally over HTTP for PWA/Service Worker testing:

```bash
python3 -m http.server 8000
```

Then visit `http://localhost:8000`.

## Deploy to GitHub Pages

1. Create a new public or private repository on GitHub named `maplerecall`.
2. Push these files to `main` (or upload them via **Add file → Upload files**).
3. Go to **Settings → Pages**.
4. Under **Build and deployment**, set **Source** to **Deploy from a branch**, select **`main`** and **`/ (root)`**, and click **Save**.
5. Your app will be live at `https://<your-username>.github.io/maplerecall/`.

## Optional PocketBase Backend

The `backend/` folder includes a hardened PocketBase schema, setup guide, validated seed files (306 questions + 10 chapters), and an automated validator:

```bash
cd backend
python3 validate_maplerecall_data.py
```

See `backend/maplerecall_pocketbase_setup.md` for local hosting and offline-first sync instructions.

## License

The code in this repository is released under the [MIT License](LICENSE) — use, copy, modify, and distribute it with the copyright notice included. The study content is based on *Discover Canada*, the official study guide published by Immigration, Refugees and Citizenship Canada; this app is an independent study aid and is not affiliated with the Government of Canada.

## Disclaimer & Privacy

MapleRecall is an independent study aid based on *Discover Canada* and is **not** affiliated with Immigration, Refugees and Citizenship Canada (IRCC) or the Government of Canada. All study progress, highlights, and optional webcam previews stay 100% private on your device.
