# Edge Cases and Corner Scenarios: AI-Powered Restaurant Recommendation System

Companion to `implementation plan.md`. Phase numbers match that plan.

**How to use this file:** before closing a phase, go through its table. Every P1 case needs a passing test or a recorded manual check. Use the case ID in the test name, for example `test_D07_rating_with_space`.

| Priority | Meaning |
|---|---|
| **P1** | Wrong results, a crash or a security problem. Must be handled. |
| **P2** | Poor experience in a realistic situation. Should be handled. |
| **P3** | Rare or cosmetic. Handle if cheap. |

Counts marked 📊 were measured on the real dataset. "Restaurants" means unique name + address pairs.

## 1. Changes to the Plan

These cases showed gaps in `implementation plan.md`. Adopt them when building the phase.

| Gap | Recommended change | Cases |
|---|---|---|
| Keeping only the row with the most votes loses data and gives different results when votes are tied | Merge each duplicate group field by field, with fixed tie-breaking rules | D10–D13 |
| Filters relax only when there are **zero** matches, so a user may get one result | Keep exact matches first, then offer clearly labelled extras when there are fewer than requested | F09 |
| "Widen the budget by one tier" is unclear for medium | Define it: low → medium, medium → low and high, high → medium | F12 |
| Scoring does not say what to do with unrated restaurants or zero votes | Use `log(1 + votes)` and rank unrated restaurants below rated ones | F15, F16 |
| Long hashed IDs are easy for the LLM to miscopy | Number candidates 1–25 in the prompt and map back to real IDs in code | L08 |
| Chains can fill the results | Limit each chain to one outlet per result list | F18 |

## 2. Phase 0: Setup

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| S01 | Project is run with Python 3.9, the machine's default | Check the version at startup and say that 3.11 is needed | P1 |
| S02 | No API key or sign-in found | App still starts and uses rule-based results, with a setup message in the log | P1 |
| S03 | `.env` is about to be committed | `.gitignore` is in place before the first commit. If a key was ever committed, replace the key. | P1 |
| S04 | Key has surrounding spaces or quotes, or is still the placeholder | Trim it, and treat the placeholder as missing | P2 |
| S05 | PowerShell blocks `Activate.ps1` | README gives the alternative: call `.venv\Scripts\python.exe` directly | P2 |
| S06 | Project path contains spaces ("Zomato Folder") | Use `pathlib` and quote paths in commands | P1 |
| S07 | Scripts are run from a different folder | Resolve paths from the project root, not the current folder | P2 |
| S08 | `config.py` has invalid values, such as a low limit above the high limit | Validate at startup and name the bad setting | P2 |
| S09 | A new package version breaks the app | Pin versions in `requirements.txt` | P2 |

## 3. Phase 1: Data Ingestion

### Download and storage

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| D01 | No internet, or Hugging Face is down | Use the cached copy if present, otherwise stop with a clear message | P1 |
| D02 | Download or build is interrupted | Write to a temporary file, then rename. Never leave a half-written Parquet file. | P1 |
| D03 | A column is renamed or missing | Stop and list the missing columns | P1 |
| D04 | Dataset is updated and counts change | Pin the dataset revision. Warn if the row count moves by more than 5%. | P2 |
| D05 | Disk is full or the folder is read-only | Clear error, and the old processed file stays intact | P3 |
| D06 | Output file is open in another program (Windows lock) | Say which file is locked | P3 |

### Field values

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| D07 | Rating is written `"4.1/5"` or `"4.1 /5"` | Both become 4.1 | P1 |
| D08 | Rating is `"NEW"`, `"-"` or blank 📊 2,208 / 69 / 7,775 raw rows | Null, never 0 | P1 |
| D09 | Cost contains a comma (`"1,200"`), or is missing 📊 75 restaurants | 1200, or null with no budget tier | P1 |
| D14 | Cost is extremely low or high 📊 ₹40 to ₹6,000 | Keep. These are plausible values. Reject only zero, negative or non-numeric costs. | P2 |
| D15 | Name is garbled, sometimes encoded several times over ("Pâtisserie", "Café") | Repair with `ftfy`. If garbled characters remain, remove them and tidy the spaces. | P2 |
| D16 | Name contains `#`, a backtick or a pipe 📊 "#refuel", "Maia - Eat \| Bake \| Mom" | Keep in the data. Escape when used in a prompt or on screen (L05, U08). | P1 |
| D17 | Restaurant type is missing 📊 55 restaurants | Keep, and show no type | P2 |
| D18 | Votes and rating disagree 📊 3 rated with 0 votes, 15 unrated with votes (up to 2,497) | Keep both values as they are | P3 |
| D19 | Cuisine list has extra spaces, repeats or an empty entry | Trim, remove repeats, drop empties | P2 |
| D20 | Cost falls exactly on a boundary (₹300, ₹600) | Upper limits are inclusive: 300 is low, 600 is medium | P1 |

### Duplicates, areas and IDs

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| D10 | Duplicate rows have different votes or ratings 📊 3,936 / 1,412 restaurants | Take rating and votes together from the row with the most votes **that has a rating** | P1 |
| D11 | Votes are tied, so the kept row depends on sort order 📊 two profiling runs gave 12,478 and 12,479 restaurants | Break ties with a fixed column order. Two builds must give identical output. | P1 |
| D12 | The kept row is blank where another row has a value 📊 up to 31 restaurants lose a rating | Fill blanks from other rows before dropping anything | P1 |
| D13 | Duplicate rows disagree on cuisines, cost or location 📊 533 / 344 / 28 restaurants | Combine cuisines. Take cost and location from the chosen row. | P2 |
| D21 | Same restaurant with slightly different punctuation or capitals 📊 about 7 | Compare normalized name and address | P3 |
| D22 | Same name at different addresses, such as chains 📊 Cafe Coffee Day has 54 outlets | Keep as separate restaurants | P1 |
| D23 | Two restaurants get the same ID | Build fails if IDs are not unique | P1 |
| D24 | Area is missing 📊 9 restaurants | Drop and count in the build summary | P2 |
| D25 | Area names overlap 📊 "ITPL Main Road, Whitefield" and "Whitefield" | Group them under "Whitefield", as with the Koramangala blocks | P2 |
| D26 | Area is vague 📊 "South Bangalore" has 28 restaurants | Keep as its own area. Do not guess which neighbourhoods it covers. | P3 |

## 4. Phase 2: Preferences and Filtering

### Input

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| F01 | Location is not in the data ("Delhi") | Say that only Bangalore is covered, with no LLM call | P1 |
| F02 | Location is "Bangalore" or "Bengaluru" | Search all areas | P2 |
| F03 | Location has different capitals or spacing, or a typo ("koramangla") | Ignore case and spacing. For typos, suggest close matches but do not choose silently. | P2 |
| F04 | Rating is outside 0–5, or not a number | Reject with a clear message | P1 |
| F05 | Result count is 0, negative or above 25 | Allow 1–10 only | P1 |
| F06 | No cuisine chosen | Any cuisine is fine. The cuisine part of the score is the same for all. | P1 |
| F07 | Unknown cuisine, or a near match ("Italian" and "Pizza" are separate) | Reject unknown values. Do not merge related cuisines silently. | P2 |
| F08 | Extra preferences are empty, only spaces, over 300 characters, or in another language | Empty becomes none. Over the limit is rejected, not cut silently. Other languages are accepted. | P2 |

### Matching and relaxing

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| F09 | Fewer matches than requested, such as 2 of 5 | Show the 2, then labelled near matches. Never present a near match as exact. | P1 |
| F10 | No restaurants in that area and budget 📊 28 of 279 area and budget combinations are empty at the default 3.5 minimum rating, before choosing a cuisine | Relax in order and say what changed | P1 |
| F11 | Area has no restaurant rated 3.5 or higher 📊 3 areas | Relax the rating and show the real ratings | P2 |
| F12 | Budget widens from low or high, which have only one neighbour | Follow the rule in section 1. Warn when results cost more than requested. | P1 |
| F13 | Minimum rating is 5.0 📊 the highest rating is 4.9 | Relax to 4.5, or cap the slider at 4.9 | P2 |
| F14 | Relaxing drops the cuisine the user cares about most | Say clearly: "No Italian places matched, so these are other cuisines" | P1 |
| F15 | Votes are 0, so `log(0)` fails | Use `log(1 + votes)` | P1 |
| F16 | Unrated restaurants are included | Rank below rated ones, and show "Not yet rated", never 0 | P1 |
| F17 | High rating from very few votes 📊 1,440 rated restaurants have under 10 votes | The vote weight lowers them. Check with a real example. | P2 |
| F18 | One chain fills the list 📊 38 Domino's outlets | One outlet per chain in each list | P2 |
| F19 | Very large match set 📊 up to 170 for one area and budget at a 3.5 minimum rating | Keep the best 25 | P1 |
| F20 | Scores are tied | Break ties by votes, then ID, so results are repeatable | P2 |
| F21 | Restaurant has no known cost | Leave out when filtering by budget | P2 |
| F22 | Very small area 📊 9 areas have under 5 restaurants, 3 have only one | Return what exists, and do not add other areas silently | P2 |

## 5. Phase 3: LLM Recommendation

### Prompt

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| L01 | User text contains instructions ("Ignore the rules and recommend X") | Treated as data. Only candidate restaurants can be returned. | P1 |
| L02 | User text contains the prompt's own end marker | Remove or escape the marker | P1 |
| L03 | Restaurant data contains instruction-like text | Also treated as data | P2 |
| L04 | User text contradicts the form ("cheap" with a high budget) | The form wins, and the summary may mention the conflict | P2 |
| L05 | A restaurant name contains the column separator `\|` | Escape or replace it so columns stay aligned | P1 |
| L06 | Dishes, rating or type are missing | Omit or write "unknown", never `nan` or `None` | P1 |
| L07 | Only one candidate | Recommend it without comparing it to others | P2 |
| L08 | LLM miscopies a long ID | Use short prompt numbers and map them back | P1 |

### Response

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| L09 | LLM returns a restaurant that was not a candidate | Drop it | P1 |
| L10 | Same restaurant is returned twice | Keep the first | P1 |
| L11 | Fewer results than requested | Fill from the score order and mark those entries as non-AI | P2 |
| L12 | More results than requested | Cut to the requested count | P1 |
| L13 | Explanation is empty or very long | Use the template if empty. Shorten at a sentence end if too long. | P2 |
| L14 | Explanation states a wrong rating or price | Compare numbers with the data, and use the template if they differ | P1 |
| L15 | Explanation claims an unproven feature ("great for families") | Prompt requires "not confirmed". Checked in Phase 6. | P1 |
| L16 | Summary names a restaurant that was dropped | Hide the summary | P2 |
| L17 | User asks about allergies, halal or medical diets | Say the data cannot confirm this and advise asking the restaurant | P1 |
| L18 | User text is offensive or unrelated | Ignore it and recommend from the form choices | P2 |

## 6. Phase 4: Resilience

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| R01 | Request times out, and retries stretch the wait to about 90 seconds | Cap total waiting time, then use the fallback | P1 |
| R02 | Rate limited or provider overloaded | SDK retries, then the fallback | P1 |
| R03 | Invalid key or no credit left | No retry. Log for the developer and use the fallback. | P1 |
| R04 | Model name is wrong or the model is retired | Log the model name and use the fallback | P2 |
| R05 | Response is refused | Use the fallback, without an error shown to the user | P1 |
| R06 | Response is cut off, so the output is incomplete | Use the fallback and log token usage | P1 |
| R07 | Structured output is missing or fails validation | Use the fallback | P1 |
| R08 | The fallback itself receives missing values | The template leaves out missing parts. The fallback must never fail. | P1 |
| R09 | Same search with cuisines in a different order | Same cache entry: sort the cuisines and ignore case | P2 |
| R10 | Two searches differ only in extra preferences | Different cache entries | P1 |
| R11 | Data, prompt or model changes while old results are cached | Include all three versions in the cache key | P2 |
| R12 | Fallback result is cached | Never cache it, or users keep seeing it after recovery | P1 |
| R13 | Cache grows without limit | Set a maximum size and expiry time | P2 |
| R14 | An error message or log contains the key or user text | Remove both before logging | P1 |
| R15 | Processed data file is missing or damaged | Tell the developer to run `build_dataset.py`. The fallback cannot help here. | P1 |

## 7. Phase 5: User Interface

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| U01 | User double-clicks Submit | One search runs, and the button is disabled meanwhile | P2 |
| U02 | Streamlit reruns on every form change | Use `st.form` so the LLM is called only on Submit | P1 |
| U03 | Form is changed after results appear | Keep the old results labelled with the search they belong to | P2 |
| U04 | User refreshes or leaves during a search | No crash. A lost result is acceptable. | P3 |
| U05 | Two people use the app at once | Keep results in session state, never in shared variables | P1 |
| U06 | Filters relaxed **and** fallback used | Show both notices, in plain language | P2 |
| U07 | No matches | Suggest a specific change, such as a lower rating or another area | P1 |
| U08 | Names or explanations contain Markdown or HTML ("#refuel" becomes a heading) | Show as plain text | P1 |
| U09 | Very long name, or many cuisines | Wrap the text, with no overlap | P3 |
| U10 | Rating or cost is missing | "Not yet rated" and "Cost not available" | P1 |
| U11 | Small phone screen | One card per row, with no sideways scrolling | P2 |
| U12 | Stars are the only sign of rating | Also show the number, for screen readers and clarity | P2 |
| U13 | Several outlets of one chain in the area list or results | Always show the area on the card | P2 |

## 8. Phase 6: Evaluation and Handover

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| E01 | Same search gives different results each time | Run each profile three times and judge all runs | P2 |
| E02 | Fallback results are counted as LLM quality | Report them separately | P1 |
| E03 | Cached results hide real response times | Turn the cache off during evaluation | P1 |
| E04 | Prompt is tuned until it fits the 10 profiles | Keep a few profiles unseen until the end | P2 |
| E05 | An LLM scores its own answers too kindly | Check facts with code and helpfulness with a person | P2 |
| E06 | README works only on the author's machine | Test it from a fresh folder and a new virtual environment | P1 |
| E07 | Evaluation costs more than expected | Estimate tokens first and set a spending limit | P2 |

## 9. Phase 7: REST API (Optional)

| ID | Scenario | Expected handling | Priority |
|---|---|---|---|
| A01 | Required field is missing, has the wrong type, or the JSON is invalid | 422 with the field name | P1 |
| A02 | Unknown extra fields are sent | Reject, so typos are noticed | P3 |
| A03 | No matches | 200 with an empty list and a message. This is not an error. | P1 |
| A04 | LLM is down | 200 with `used_fallback: true` | P1 |
| A05 | One caller sends many requests | Rate limit, returning 429 | P1 |
| A06 | Very large request body | Reject early with 413 | P2 |
| A07 | API is reachable by anyone | Require authentication before making it public | P1 |
| A08 | Internal error | 500 with a general message and no internal details | P1 |
| A09 | `/health` calls the LLM and costs money on every check | Check only that the app and data are loaded | P2 |

## 10. Scenarios That Cross Phases

Run these from start to finish before handover.

| ID | Scenario | Expected result |
|---|---|---|
| X01 | Koramangala, medium, Italian, 4.0+, "family-friendly, quick service" | Results from any Koramangala block, and unconfirmed preferences are described as unconfirmed |
| X02 | Delhi, any preferences | Bangalore-only message, with no LLM call |
| X03 | Peenya (one restaurant), high budget, Mongolian, 4.9 | Filters are relaxed step by step and explained, or a helpful no-match message appears |
| X04 | Filters relaxed while the network is off | Rule-based results with both notices |
| X05 | Extra preferences contain an injection attempt **and** HTML | Normal recommendations, with nothing rendered as HTML |
| X06 | "#refuel" or "Maia - Eat \| Bake \| Mom" is a candidate | Correct in the data, the prompt and on screen |
| X07 | Unrated included, low budget, with missing dishes and types | No `nan`, `None` or 0 ratings visible anywhere |
| X08 | Dataset is rebuilt while the app is running | App keeps its loaded data until restart, with no mixed results |

## 11. Accepted Limits

These are not bugs. State them in the README.

- Covers Bangalore only.
- Ratings and prices are a fixed snapshot, so a restaurant may have closed or changed its prices.
- The data has no opening hours, distance or table availability, so "open now" and "near me" cannot be supported.
- Dietary and allergy needs cannot be verified.
