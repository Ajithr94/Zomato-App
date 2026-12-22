# Deployment Plan: Bangalore Bites on Vercel

How to put the restaurant recommender online at a public Vercel URL.

**Status (22 December 2026):** the code changes in section 5 are done (API, front end in `public/`, `main.py`, `vercel.json`, split requirements), and all tests pass on Python 3.11 and 3.12. The processed data file is committed (the dataset declares no licence; the owner chose to publish it). Still open: the Vercel dashboard steps (sections 6–8).

Vercel facts below were checked against Vercel's documentation on 22 December 2026. Items marked **(check)** could not be confirmed and should be verified in the Vercel dashboard before relying on them.

## 1. Summary

| Question | Answer |
|---|---|
| Can the current Streamlit app run on Vercel as it is? | **No.** See section 2. |
| What runs on Vercel instead? | A small **FastAPI** backend that reuses all the existing recommendation code, plus a **static front end** (HTML, CSS, JavaScript) built from the Bangalore Bites design and the existing GSAP animations. |
| What stays the same? | Filtering, prompt, Groq client, answer checks, fallback and cache (`src/`). The Streamlit app keeps working locally. |
| Main risk | A public URL lets anyone use up the free Groq limit of 100 requests a day. Section 7 covers protection. |
| Cost | Vercel Hobby (free) is enough for a personal demo. Groq costs about $0.001 a search on a paid Groq plan. |
| Effort | About 2–3 days: 1 day for the API and tests, 1 day for the front end, half a day for setup and checks. |

## 2. Why Streamlit cannot be deployed to Vercel directly

- Vercel runs Python as **functions** for FastAPI, Flask and Django apps. A function must expose a top-level `app` (or `application`) object. Streamlit is not one of these frameworks; it runs its own long-lived server.
- Streamlit keeps each visitor's session over a **WebSocket** for as long as the tab is open. Vercel does support WebSockets with Fluid compute, but a connection **closes when the function reaches its maximum duration (300 seconds on Hobby)**, and each connection is tied to one instance. A Streamlit session would drop every few minutes and lose its state.
- Vercel's documentation has WebSocket examples only for FastAPI and Flask, and none for Streamlit.

**If you want to keep Streamlit exactly as it is, use another host** (section 11). Everything else in this plan is about Vercel.

## 3. Target architecture

```
Browser
  │  GET /            → public/index.html, app.js, styles.css, GSAP  (Vercel CDN)
  │  POST /api/recommendations
  │  GET  /api/meta/locations, /api/meta/cuisines, /api/health
  ▼
Vercel Function (Python 3.12, FastAPI, Fluid compute)
  │  loads data/processed/restaurants.parquet once per instance
  │  src/recommender.py → filtering → prompt → Groq → parser / fallback
  ▼
Groq API (openai/gpt-oss-120b)          GROQ_API_KEY from Vercel environment variables
```

- **One function** serves the whole API. Vercel detects FastAPI from `requirements.txt` and an entrypoint file named `main.py`, `app.py`, `index.py` or similar.
- **Static files** in `public/` are served by Vercel's CDN at matching paths (`public/app.js` → `/app.js`). They never reach Python.
- **The cache stays in memory**, so each instance has its own. That is fine for a demo. For a shared cache, add Upstash Redis from the Vercel Marketplace later.

## 4. Vercel limits that apply

| Limit | Value | Fit for this app |
|---|---|---|
| Python versions | 3.12 (default), 3.13, 3.14, 3.15 | The project uses 3.11 locally. Run the tests on 3.12 before deploying. |
| Function bundle size (Python) | 500 MB uncompressed | Dependencies come to about 220 MB (pandas 79 MB, pyarrow 91 MB, numpy 37 MB, the rest under 15 MB). Streamlit (41 MB) is not needed in the function. |
| Maximum duration | Hobby 300 s. Pro up to 800 s. | A search takes about 1 s, and the Groq call is capped at 45 s. |
| Memory | Hobby 2 GB / 1 vCPU | The data uses a few MB. |
| Request and response body | 4.5 MB | A request is under 1 KB and a response about 10 KB. |
| Hobby included usage | 1,000,000 invocations, 4 CPU-hours, 100 GB transfer a month | Far more than a demo needs. |
| Runtime logs | Hobby 1 hour, Pro 1 day | Enough to debug a failed deploy. Long-term logs need a log drain **(check plan)**. |
| Commercial use on Hobby | **(check)** Vercel's terms page | Move to Pro ($20 per developer a month) if the app is used commercially. |

## 5. Work to do in the repository

### 5.1 Data file

The app needs `data/processed/restaurants.parquet` (0.8 MB), but `data/` is git-ignored, and Vercel builds from GitHub.

- [x] Check the licence of the Hugging Face dataset `ManikaSaini/zomato-restaurant-recommendation` allows redistribution, because the repository is public.
- [x] If it does, commit only the processed file. Add `!data/processed/restaurants.parquet` after `data/` in `.gitignore` (and change `data/` to `data/*` so the exception works).
- [ ] If it does not, make the repository private, or run `scripts/build_dataset.py` as the Vercel build command **(check that Vercel's build step can run a Python script and keep its output in the function bundle)**.

### 5.2 Dependencies

Vercel installs everything in `requirements.txt` into the function. Keep it to what the API needs.

- [x] `requirements.txt` (deployed): `fastapi`, `groq`, `pandas`, `pyarrow`, `pydantic`, `python-dotenv`, `ftfy` (only if imported at runtime). Pin versions.
- [x] `requirements-dev.txt` (local only): `-r requirements.txt`, then `streamlit`, `pytest`, `httpx` (for FastAPI tests), `huggingface_hub`.
- [x] Add `.python-version` containing `3.12`.
- [x] Update the README's setup command to `pip install -r requirements-dev.txt`.

### 5.3 API (Phase 7 of `implementation plan.md`)

Follow the contract in section 6 of `architecture.md`, under `/api`.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Returns `{"status": "ok", "restaurants": 12431}`. Used by uptime checks. |
| `GET /api/meta/locations` | Area list for the form. |
| `GET /api/meta/cuisines` | Cuisine list for the form. |
| `POST /api/recommendations` | Takes `UserPreferences` as JSON, returns `RecommendationResult` with each restaurant's name, area, cuisines, rating, votes, cost, explanation and near-match details. |

- [x] `src/api/server.py`: create `app = FastAPI()`. Load `Settings`, `RestaurantStore`, `GroqClient` and `RankingCache` once at import, so each instance loads the data once.
- [x] `main.py` at the project root: `from src.api.server import app`. This is the entrypoint Vercel looks for.
- [x] Return 422 for invalid input (Pydantic does this) and 400 for an unknown area or cuisine (`UnknownValueError`).
- [x] Never log the API key or the user's free text (same rule as now).
- [x] Do not set CORS headers. The front end is served from the same domain.
- [x] `tests/test_api.py`: valid search, invalid budget, text over 300 characters, unknown area, no matches, Groq failure → fallback, and health. Use FastAPI's `TestClient` with the fake LLM already used in `tests/test_recommender.py`.

### 5.4 Front end

Rebuild the screen as static files, using `bangalore_bites_desktop/code.html` as the starting point.

- [x] `public/index.html`, `public/styles.css`, `public/app.js`.
- [x] Copy `src/app/vendor/gsap/*.min.js` to `public/vendor/gsap/` and load them with normal `<script src>` tags. The base64 loader is only needed because of Streamlit and can be dropped.
- [x] Port `src/app/motion.js`, keeping the reduced-motion rule and the CSS fallback.
- [x] Fill the area and cuisine lists from `/api/meta/*`.
- [x] Insert every value from the API with `textContent` or `createElement`, never `innerHTML`, so restaurant names and AI text cannot add markup (the same rule as `views.text` today).
- [x] Keep all current behaviour: loading cards, the disabled button while searching, notices (relaxed filters, unconfirmed wishes, fallback), no-match message, example searches, Edit search and scroll-to-results on phones.
- [x] Show a clear message for HTTP 429 (rate limited) and for network errors.

### 5.5 Vercel configuration

- [x] `vercel.json`, to keep unneeded files out of the function bundle:

```json
{
  "functions": {
    "main.py": {
      "excludeFiles": "{tests/**,evaluation/**,bangalore_bites_desktop/**,bangalore_bites_mobile/**,scripts/**,src/app/**,public/**,data/raw/**,.streamlit/**}"
    }
  }
}
```

  Python bundles include every file reachable at build time, so this matters. Check the exact `excludeFiles` behaviour in the build log **(check)**.
- [ ] Confirm `data/processed/restaurants.parquet` is still in the bundle after the exclusions. The API reads it with a path from the project root. (`tests/test_web.py` checks that `vercel.json` does not exclude it; the real bundle can only be checked in the first preview build log.)

## 6. Environment variables

| Name | Value | Environments |
|---|---|---|
| `GROQ_API_KEY` | The Groq key from https://console.groq.com/keys | Production and Preview. Mark it **Sensitive**, so it cannot be read back. |
| `LLM_MODEL` (optional) | `openai/gpt-oss-120b` | Only if overriding `src/config.py`. |

- Add them in **Project → Settings → Environment Variables**, or with `vercel env add GROQ_API_KEY`.
- Changes apply only to **new deployments**. Redeploy after changing a value.
- Consider a **separate Groq key for Preview**, so testing cannot use up the production limit.
- Never commit `.env`. `vercel env pull` writes a local `.env.local` for `vercel dev`; it is covered by the existing `.env.*` rule in `.gitignore`.

## 7. Protecting the Groq limit

A public URL means anyone can trigger Groq requests. On Groq's free plan that is **100 requests a day and 8,000 tokens a minute**, enough for about 3 searches a minute. When the limit is reached, the app still works with rule-based results and a notice.

| Measure | How | Plan |
|---|---|---|
| Vercel WAF rate limit | One rule on path `/api/recommendations`: **5 requests per 60 seconds per IP**, action 429. Hobby allows one rate-limit rule. | Hobby |
| Answer cache | Already built: identical searches within an hour reuse the answer, per instance. | All |
| Rule-based fallback | Already built: a 429 from Groq gives ranked results, not an error. | All |
| Private demo | **Vercel Authentication** (visitors need a Vercel login) is on Hobby. A **password** costs $20 a month on Pro. | Hobby or Pro |
| More capacity | Groq's paid Developer plan: 1,000 requests and 250,000 tokens a minute. | Groq |

The in-memory cache and any app-level counter are **per instance**, not global. A global daily cap needs a shared store such as Upstash Redis.

## 8. Deployment steps

1. **Prepare locally**
   - [ ] Finish sections 5.1–5.5.
   - [x] Run `pytest` on Python 3.12. All tests pass.
   - [x] Run the web version locally and search. Done with `scripts/serve_web.py`, which serves `public/` and the API together the way Vercel will. Optional: install the Vercel CLI (`npm i -g vercel`, version 48.1.8 or later for FastAPI; needs Node.js) and run `vercel dev` for a closer copy of Vercel.
2. **Create the project**
   - [ ] Go to https://vercel.com/new and import `Ajithr94/Zomato-App`.
   - [ ] Framework Preset: **FastAPI** (detected automatically). Root Directory: the repository root.
   - [ ] Add the environment variables from section 6 before the first deploy. The first deployment of a new project goes straight to production.
3. **Deploy a preview first**
   - [ ] Push to a branch such as `deploy/vercel`. Vercel builds a preview URL.
   - [ ] Run the checks in section 9 on that URL.
4. **Go to production**
   - [ ] Merge into `main`. Pushes to the production branch (`main`) deploy to production automatically. `vercel --prod` does the same from the CLI.
   - [ ] Add the WAF rule from section 7 in **Project → Firewall**.
   - [ ] Optional: add a custom domain in **Project → Settings → Domains**.

## 9. Checks before and after going live

| Check | How | Expected |
|---|---|---|
| Health | `GET /api/health` | 200 and 12,431 restaurants |
| Real search | Koramangala, medium, Italian | 5 cards with AI explanations in a few seconds |
| No matches | Peenya, high budget, rating 4.8 | Friendly message, no Groq call |
| Fallback | Preview deployment with `GROQ_API_KEY` removed | Rule-based results and the fallback notice |
| Invalid input | POST with `"budget": "cheap"` | 422 |
| Rate limit | 6 searches within a minute | The sixth gets 429 and a clear message on screen |
| Markup safety | Extra wishes containing `<b>test</b>` | Shown as text, never bold |
| Phone | 390 px and 320 px wide | No sideways scrolling, results scroll into view |
| Reduced motion | Turn on reduced motion in the system | Everything visible immediately |
| Cold start | First request after 15 minutes idle | Under about 5 s (pandas and the data load once) |
| Secrets | View the page source and the network tab | No key anywhere |

## 10. Running it after launch

- **Logs:** Project → Logs. Look for "Using rule-based ranking" to see Groq failures, and the token counts.
- **Groq usage:** https://console.groq.com shows daily requests and tokens.
- **Rollback:** in Project → Deployments, promote the previous production deployment.
- **Updates:** push to `main`. Every pull request gets its own preview URL to check first.
- **Model retirement:** if Groq retires `openai/gpt-oss-120b`, set `LLM_MODEL` to a replacement that supports strict structured outputs and redeploy.
- **Data refresh:** rebuild the parquet locally with `scripts/build_dataset.py`, commit it and push.

## 11. Alternatives if Vercel is not required

These run the current Streamlit app with no code changes.

| Host | Why consider it |
|---|---|
| Streamlit Community Cloud | Free, made for Streamlit, deploys from the GitHub repository, has a secrets manager. |
| Hugging Face Spaces (Streamlit) | Free tier, and the dataset already comes from Hugging Face. |
| Render or Railway | A normal long-running server, so WebSockets work. Small monthly cost. |

These still need the data file (section 5.1), `GROQ_API_KEY` as a secret, and the `server.address = "localhost"` line in `.streamlit/config.toml` removed or overridden so the server accepts outside connections.

## 12. Risks

| Risk | Response |
|---|---|
| Groq limit used up by strangers | WAF rule, cache, fallback, or Vercel Authentication (section 7) |
| Dataset licence does not allow redistribution | Private repository, or build the data during deployment (section 5.1) |
| Bundle grows past 500 MB | Keep Streamlit and test tools out of `requirements.txt`. Use `excludeFiles`. |
| Cold starts feel slow | Load the data at import time. Pro's longer-lived instances help. |
| Front end and Streamlit drift apart | Both call `src/recommender.py`. Keep notice texts in one place (`src/`) and test both. |
| Hobby terms do not allow the use case | Move to Pro **(check terms)** |

## 13. Checklist

- [x] Dataset licence checked, parquet file available to the build
- [x] `requirements.txt` trimmed, `requirements-dev.txt` and `.python-version` added
- [x] FastAPI app and `main.py` entrypoint, with tests passing on Python 3.12
- [x] Static front end in `public/`, with GSAP and safe text insertion
- [x] `vercel.json` with `excludeFiles`
- [ ] `GROQ_API_KEY` set as Sensitive for Production and Preview
- [ ] Preview deployment passes every check in section 9
- [ ] Production deployed, WAF rate-limit rule added
- [ ] README updated with the live URL and the deployment steps
