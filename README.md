# Bangalore Bites

Suggests restaurants in Bangalore that fit your area, budget, cuisine and rating, and explains why each one fits.

Ordinary code filters about 12,400 restaurants down to at most 25. An LLM, reached through [Groq](https://groq.com), then ranks and explains them. If Groq is unavailable, the app still gives results ranked by rating, popularity and cuisine.

## Setup

You need Windows, [Python 3.11](https://www.python.org/downloads/) or newer (the online version runs on 3.12), and an internet connection. The commands are for PowerShell and run from the project folder. They call the project's own Python directly, so you don't need to activate the environment.

1. **Install the packages.**

   ```powershell
   py -3.11 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

2. **Add a Groq key.** Create one at https://console.groq.com/keys, then copy the example file and replace the placeholder in `.env` with your key. Git ignores `.env`, so never put the key anywhere else.

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   You can skip this step. The app then gives rule-based results only.

3. **Build the restaurant data.** This downloads about 150 MB the first time.

   ```powershell
   .venv\Scripts\python.exe scripts\build_dataset.py
   ```

   It should report 12,431 restaurants in 93 areas. You can ignore a warning about `HF_TOKEN`.

## Run

**In the browser:**

```powershell
.venv\Scripts\python.exe -m streamlit run src\app\ui.py
```

Open http://localhost:8501 if it doesn't open by itself. Press Ctrl+C in PowerShell to stop the app.

**The web version** (the one deployed to Vercel: a FastAPI backend plus the page in `public/`):

```powershell
.venv\Scripts\python.exe scripts\serve_web.py
```

Open http://127.0.0.1:8000. Both versions use the same recommendation code, data and `.env`.

**From the command line:**

```powershell
.venv\Scripts\python.exe scripts\recommend_cli.py --location Koramangala --budget medium --cuisine Italian --extra "quick service"
```

Add `--help` to see every option, or `--verbose` to see token use and timing.

## Test

```powershell
.venv\Scripts\python.exe -m pytest
```

The tests need no key and make no network calls. To check the quality of real answers, run the evaluation. It uses about 30 of your daily Groq requests and takes about 10 minutes:

```powershell
.venv\Scripts\python.exe scripts\evaluate.py --runs 3 --output evaluation\results.json
```

The latest findings are in [evaluation/report.md](evaluation/report.md).

## Settings

Set these in `.env`. The other settings, such as budget limits, are in `src/config.py`. After changing a budget limit, build the data again.

| Setting | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | None | Your Groq key |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Must support Groq's strict structured outputs |
| `LLM_EFFORT` | `low` | `low`, `medium` or `high` |
| `LLM_TIMEOUT_SECONDS` | `30` | Limit for each attempt. The total wait is capped at 45 seconds. |

## Known limits

- **Bangalore only.** The data has no other cities.
- **Fixed snapshot.** Ratings and prices are not live, and a restaurant may have closed.
- **No opening hours, distances or table availability,** so "open now" and "near me" don't work.
- **Allergies and diets can't be checked.** The same goes for wishes such as "family-friendly" or "quiet". The app says so, but always ask the restaurant.
- **AI wording can be wrong.** Code checks that every restaurant is real, that ratings, votes and prices are correct, and that common promises such as "live music" aren't made without evidence. Other wording isn't checked.
- **Groq limits.** A limit of 8,000 tokens a minute allows about two or three searches a minute. Beyond that, the app waits briefly and then shows rule-based results.
- **Your own computer only.** The app has no sign-in, so `.streamlit/config.toml` stops other devices opening it.
- **What is sent to Groq:** your form choices, anything you type under "Anything else?", and the restaurants being compared. Don't type personal details.

## Troubleshooting

| Problem | Fix |
|---|---|
| "This project needs Python 3.11 or newer" | Use `.venv\Scripts\python.exe`, as in the commands above |
| "Restaurant data not found" | Run `scripts\build_dataset.py` |
| "AI recommendations are unavailable right now" | The PowerShell window shows the reason, such as a missing key or a rate limit |
| PowerShell blocks `Activate.ps1` | You don't need it. Use the commands above. |

## Where things are

| Path | Contents |
|---|---|
| `src/ingestion/` | Downloads and cleans the data |
| `src/store.py`, `src/filtering.py` | Look up and filter restaurants |
| `src/prompt.py`, `src/llm/`, `src/parser.py` | Ask Groq and check its answer |
| `src/fallback.py`, `src/cache.py` | Rule-based results and reuse of earlier answers |
| `src/recommender.py` | Runs the whole flow |
| `src/app/` | Streamlit interface: `ui.py` (form and flow), `views.py` (result cards), `style.py` (dark theme CSS) |
| `src/api/server.py`, `main.py` | REST API for the web version; `main.py` is Vercel's entrypoint |
| `public/` | Web version's page: `index.html`, `styles.css`, `app.js` (form and results), `motion.js` (GSAP animations) |
| `vercel.json`, `requirements.txt` | Vercel setup and the packages deployed; `requirements-dev.txt` adds local tools |
| `scripts/` | Commands to build, search and evaluate |

[architecture.md](architecture.md) explains the design, `implementation plan.md` records how it was built, and `deployment plan.md` explains how to put it on Vercel.
