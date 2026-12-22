# Phase-Wise Implementation Plan: AI-Powered Restaurant Recommendation System

Based on `problem statement.md` (what to build) and `architecture.md` (how it is designed).

Each phase ends with something you can run and a check that must pass before the next phase starts.

## 1. Phases at a Glance

| Phase | Outcome | Depends on | Problem statement step |
|---|---|---|---|
| 0. Setup | Working Python environment and project skeleton | None | None |
| 1. Data ingestion | Clean `restaurants.parquet` | 0 | Data Ingestion |
| 2. Preferences and filtering | Preferences in, at most 25 candidates out | 1 | User Input, Integration Layer |
| 3. LLM recommendation (Groq) | Ranked, explained results from the command line | 2 | Integration Layer, Recommendation Engine |
| 4. Resilience | Useful results even when the LLM fails | 3 | Recommendation Engine |
| 5. User interface | Streamlit form and result cards | 4 | User Input, Output Display |
| 6. Evaluation and handover | Quality checked, README complete | 5 | All |
| 7. REST API (optional) | FastAPI endpoints | 4 | None |

**Smallest useful version:** Phases 0–3 plus a basic Phase 5 screen.

## 2. Dataset Findings That Change the Architecture

The real dataset was profiled while writing this plan. Where this section and `architecture.md` disagree, follow this section.

| Finding | Action |
|---|---|
| 51,717 rows, but only **12,499** unique `name` + `address` pairs. The same restaurant is listed repeatedly. | Merge duplicates field by field: rating and votes from the rated row with the most votes, blanks filled from other rows, and cuisines, dishes and listing types combined. |
| Every area is in **Bangalore**. `listed_in(city)` holds neighbourhoods, not cities. | Set `city = "Bangalore"` and filter on `location` (93 areas). "Delhi" is not supported by this data. |
| Koramangala is split into "1st Block" to "8th Block". Plain "Koramangala" has only 9 restaurants. | Add an `area_group` field so "Koramangala" matches all its blocks. |
| About 24% of unique restaurants (2,997 of 12,478) have no rating. | Exclude by default and add an "include unrated" option. |
| Median cost for two is ₹400. The architecture's tiers (500 / 1000) would split restaurants 72% / 21% / 6%. | Start with low ≤ ₹300, medium ₹301–600, high > ₹600. Confirm the split in Phase 1. |
| Ratings appear as both `"4.1/5"` and `"4.1 /5"`. | Split on `/` and trim spaces. |
| 63% of unique restaurants have no `dish_liked`. | Treat as optional and omit it from the prompt when empty. |
| Some names contain garbled characters (73 found). | Repair with `ftfy`, and leave the original if repair fails. |
| Parquet download is about 150 MB, mostly reviews and menus. | Load only the needed columns. |

### Changes to the LLM design

The LLM provider is **Groq**, replacing Claude in `architecture.md`. Groq details below were checked against its documentation on 20 December 2026.

| Architecture says | Use instead | Why |
|---|---|---|
| Claude API (`anthropic` SDK) | Groq API (`groq` SDK) with `openai/gpt-oss-120b` | Project decision. This is a Groq production model that supports strict structured outputs. |
| Ask for JSON, then strip code fences | Structured outputs with `strict: true` | Groq guarantees that the output matches the schema |
| Custom retry loop | The SDK's `max_retries=2` and `timeout=30` | Retries are built in. The total wait is capped at 45 seconds (`llm_total_timeout_seconds`). |
| Temperature 0.2–0.4 | Keep 0.2, with `reasoning_effort` set to `low` | Groq accepts temperature. Low effort saves time and tokens. |

Avoid `llama-3.3-70b-versatile` and `llama-3.1-8b-instant`. They appear in many tutorials, but Groq has deprecated them and neither supports strict structured outputs.

## 3. Phase 0: Setup

**Tasks**

- [x] Create a virtual environment with **Python 3.11**. The default `python` on this machine is 3.9, so call 3.11 explicitly.
- [x] Create the folders from section 4 of `architecture.md`.
- [x] Write `requirements.txt`: `huggingface_hub`, `pandas`, `pyarrow`, `pydantic`, `anthropic`, `streamlit`, `python-dotenv`, `ftfy`, `pytest`. Pin versions once installed.
- [x] Write `src/config.py` with the model name, candidate limit, budget limits, timeout and effort.
- [x] Run `git init` and add a `.gitignore` covering `.env`, `.venv/` and `data/`.
- [x] Set up Groq access (needed from Phase 3): create a key at https://console.groq.com/keys and put `GROQ_API_KEY` in `.env`. Commit only `.env.example`.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Done when:** all packages import, `pytest` starts, and `git status` does not list `.env`.

## 4. Phase 1: Data Ingestion

**Files:** `src/ingestion/loader.py`, `src/ingestion/preprocess.py`, `src/models.py`, `scripts/build_dataset.py`, `tests/test_preprocess.py`

**Tasks**

- [x] Load only the needed columns, and stop with a clear error if any is missing.
- [x] Parse ratings. `"NEW"`, `"-"` and blank become null.
- [x] Parse cost (`"1,200"` → `1200`). Keep the 46 restaurants with no cost, but leave their budget tier null.
- [x] Split cuisines and dishes into trimmed lists. Convert Yes/No columns to booleans.
- [x] Repair garbled text.
- [x] Merge listing types, deduplicate, and drop rows missing name, location or cuisines.
- [x] Add `city`, `area_group`, `budget_tier` and a stable `id` derived from name + address.
- [x] Save the Parquet file and print a summary: rows, missing values, areas, tier split.

**Tests:** both rating formats, `"NEW"`, `"-"`, null, `"1,200"`, missing cuisines, duplicates with different listing types, and identical IDs across two builds.

**Done when:** the build produces 12,431 restaurants across 93 areas, IDs are unique, and the budget split looks reasonable (measured: 41% low, 39% medium, 19% high).

## 5. Phase 2: Preferences and Filtering

**Files:** `src/store.py`, `src/filtering.py`, `src/models.py`, `tests/test_filtering.py`

**LLM use:** none. This phase is plain Python and needs no API key. It prepares the candidates that Groq ranks in Phase 3.

**Tasks**

- [x] Define `UserPreferences`: location, budget, cuisines, minimum rating (default 3.5), extra preferences (max 300 characters), result count (default 5), include unrated.
- [x] Build `RestaurantStore` with `get_locations()`, `get_cuisines()` and `get_by_ids()`.
- [x] Apply the filters: location or area group, budget, cuisine, rating.
- [x] Score the matches and keep the top 25: `0.5 × rating + 0.3 × log(votes) + 0.2 × cuisine match`, each normalized to 0–1. Use fixed scales (ratings from 2.5 to 5, votes up to 20,000), so one restaurant's score doesn't depend on the others. Show one outlet per chain.
- [x] If there are fewer matches than requested, keep the exact ones first and add labelled near matches. Relax in order: drop cuisine, lower the rating by 0.5, widen the budget by one tier (medium widens both ways).

**Why relaxation matters:** only 134 restaurants in the whole dataset are Italian, cost ₹501–1,000 and are rated 4.0 or higher. No single area has more than 9 of them.

**Tests:** each filter alone, tier boundaries (300/301, 600/601), "Koramangala" matching its blocks, relaxation order, unknown location, unrated restaurants, and the limit of 25.

**Done when:** five varied sample searches return sensible candidates, and every candidate meets the filters or the relaxation is reported.

## 6. Phase 3: LLM Recommendation (Groq)

**Files:** `src/prompt.py`, `src/llm/base.py`, `src/llm/groq_client.py`, `src/parser.py`, `src/recommender.py`, `scripts/recommend_cli.py`, `tests/test_prompt.py`, `tests/test_parser.py`

**Tasks**

- [x] Switch the Phase 0 setup from Claude to Groq: replace `anthropic` with `groq` in `requirements.txt`, and update `src/config.py`, `.env.example` and `tests/test_config.py` (key name, model, effort values, token limit, temperature).
- [x] Write the system prompt using the rules in section 5.4 of `architecture.md`.
- [x] Build the user prompt with preferences and a compact candidate table. Place the free-text preferences in a marked block, to be treated as data and not as instructions.
- [x] Define the output model and the `LLMClient` interface. The interface returns an `LLMRanking`, not raw text.
- [x] Implement `GroqClient`.
- [x] Measure the tokens used by a full 25-candidate request and check it fits the account's per-minute limit.
- [x] Validate the result: drop IDs not in the candidate list, remove duplicates, renumber ranks, limit to the requested count.
- [x] Join name, cuisine, rating and cost from the store. Never display facts written by the LLM in those fields.
- [x] Add a command-line script that runs the full flow.

```python
class RankedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")   # required by strict mode
    id: int                                     # candidate number in the prompt, 1-25
    explanation: str

class LLMRanking(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recommendations: list[RankedItem]           # best first
    summary: str

client = Groq(timeout=30, max_retries=2)        # reads GROQ_API_KEY
response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ],
    temperature=0.2,
    reasoning_effort="low",
    include_reasoning=False,
    max_completion_tokens=4000,                 # includes reasoning tokens
    response_format={
        "type": "json_schema",
        "json_schema": {
            "name": "restaurant_ranking",
            "strict": True,
            "schema": LLMRanking.model_json_schema(),
        },
    },
)
ranking = LLMRanking.model_validate_json(response.choices[0].message.content)
```

This request was confirmed against the live API on 20 December 2026. Strict mode guarantees the structure, not the facts, so the ID and fact checks above are still needed. The model name belongs in `config.py`, so `openai/gpt-oss-20b` (faster and cheaper) can be compared in Phase 6.

**Groq limits and prices for `openai/gpt-oss-120b`**

| Item | Listed value |
|---|---|
| Lowest listed limits (check your own on the Groq limits page) | 10 requests a minute, 100 a day, 8,000 tokens a minute, 200,000 a day |
| Paid Developer plan | 1,000 requests and 250,000 tokens a minute |
| Price per million tokens | $0.33 input, $0.71 output |

Measured: a full 25-candidate request uses about 2,300 prompt and 500 completion tokens, and this account's limits are 8,000 tokens a minute and 100 requests a day. Expect about two searches a minute. Keep the prompt compact.

**Tests (no API calls):** all candidates appear in the prompt, injected instructions stay in the marked block, invented IDs are dropped, duplicates are removed.

**Done when:** the command-line script returns ranked, explained results for three real searches, and every restaurant exists in the dataset.

## 7. Phase 4: Resilience

**Files:** `src/fallback.py`, `src/cache.py`, `src/llm/groq_client.py`, `src/recommender.py`, `tests/test_recommender.py`

| Situation | Behaviour |
|---|---|
| Timeout, connection error or server error | SDK retries, then rule-based ranking |
| Rate limit (429), likely on Groq's lowest limits | SDK retries. If the limit has not cleared, or the daily limit is used up, rule-based ranking. |
| Request too large for the token limit (413) | Log it, then rule-based ranking |
| Invalid key or bad request | Log clearly for the developer, then rule-based ranking |
| Response refused, empty, or cut off (`finish_reason` is `length`) | Rule-based ranking |
| No valid restaurant IDs returned | Rule-based ranking |
| No matches after relaxing filters | Friendly message and no LLM call |

**Tasks**

- [x] Build the fallback: Phase 2 score order plus a template explanation built from real data.
- [x] Return `used_fallback` and `relaxed_filters` with every result.
- [x] Cache successful results by preferences. Do not cache fallback results. The cache lives in memory, so pass one shared `RankingCache` from the Phase 5 interface.
- [x] Log candidate count, response time, token usage and fallback reason. Never log keys or the user's free text.

**Done when:** every row in the table has a passing test with a fake LLM client, and the script still returns results with the network disconnected.

## 8. Phase 5: User Interface

**Files:** `src/app/ui.py`, `.streamlit/config.toml`, `tests/test_ui.py`

**Tasks**

- [x] Build the form: searchable location list, budget choice showing rupee ranges, cuisine multi-select, rating slider, free-text box, "include unrated" checkbox.
- [x] Fill locations and cuisines from the store, and state that the data covers Bangalore.
- [x] Show a loading message while waiting.
- [x] Show the summary, then one card per restaurant: **name, cuisine, rating** (with votes), **estimated cost for two** and **AI explanation**.
- [x] Show notices for relaxed filters, fallback results and no matches.
- [x] Load the store once with `st.cache_resource`. Never render LLM text as HTML.

```powershell
.venv\Scripts\python.exe -m streamlit run src/app/ui.py
```

**Done when:** a first-time user can get recommendations without help, all five required output fields are shown, and each notice has been seen working.

## 9. Phase 6: Evaluation and Handover

**Tasks**

- [x] Write 10 test profiles: common and rare cuisines, each budget, tight filters, vague extras, and one prompt-injection attempt.
- [x] Run them against Groq and record the results. Space out the calls to stay within the per-minute and daily limits.
- [x] Compare models or effort levels if cost or speed is a concern.
- [x] Write the README: setup, data build, running, testing, known limits.
- [x] Update `architecture.md` with the changes in section 2.

| Measure | Target |
|---|---|
| Recommended restaurants that exist in the candidate list | 100% |
| Facts in explanations that match the data | 100% |
| Unconfirmed preferences (such as "family-friendly") described as unconfirmed | 100% |
| Explanations rated helpful by a reviewer | At least 8 of 10 profiles |
| Typical response time | Under 15 seconds |

**Files:** `scripts/evaluate.py`, `tests/test_evaluate.py`, `evaluation/`, `README.md`, `architecture.md`

**Done when:** targets are met or the gaps are written down, and someone else can run the project using only the README.

**Status:** four targets met. Helpfulness awaits a reviewer using `evaluation/review.md`. Results and gaps are in `evaluation/report.md`. The README was followed in a new folder with a new environment, and the data build and tests gave the same results.

## 10. Phase 7 (Optional): REST API

Build this only if another application needs the service. Streamlit can call `recommender.py` directly.

- [x] Add `POST /recommendations`, `GET /meta/locations`, `GET /meta/cuisines` and `GET /health`, following section 6 of `architecture.md`. Built under `/api/` for Vercel, plus `GET /api/meta/budgets`.
- [x] Add FastAPI to `requirements.txt` (Uvicorn and httpx went to `requirements-dev.txt`, since Vercel does not need them), and test valid, invalid and no-match requests.

**Done when:** the endpoints match the documented contract and their tests pass.

**Status:** done, as part of the Vercel work in `deployment plan.md`. `src/api/server.py` holds the API, `tests/test_api.py` its 13 tests, and `public/` a static web page that uses it.

## 11. Risks

| Risk | Response |
|---|---|
| Users expect other cities | State the Bangalore limit in the interface. Adding cities needs another dataset. |
| "Family-friendly" and "quick service" are not data fields | Infer cautiously from restaurant type and say when unconfirmed. Review snippets can be added later. |
| Ratings and prices are a fixed snapshot | Label cost as "estimated" and do not claim live information |
| Groq rate limits are reached during demos or testing | Cache repeated searches, use the fallback, or move to the paid plan |
| Groq retires the model | Keep the model name in `config.py` and check Groq's deprecations page before release |
| Users type personal details in the free-text box, which is sent to Groq | Tell users not to, and send only the preference fields |
| API cost grows with use | Keep the 25-candidate limit and cache, and track token usage from Phase 4 |
| Dataset changes or disappears | Keep the processed Parquet file and record the dataset revision used |

## 12. Decisions Needed

| Decision | Default in this plan | Needed by |
|---|---|---|
| Is Bangalore-only coverage acceptable? | Yes | Phase 1 |
| Are the budget tiers right (₹300 / ₹600)? | Yes, after checking the split | Phase 1 |
| Which LLM? | **Decided: Groq**, with `openai/gpt-oss-120b`. `gpt-oss-20b` was tested and is worse. | Done |
| Are Groq's lowest limits enough, or is the paid plan needed? | Enough for one person: about 3 searches a minute and 100 a day. A demo for several people needs the paid plan. | Before any demo |
| Is the REST API required? | No | After Phase 4 |
