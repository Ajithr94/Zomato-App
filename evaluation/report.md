# Evaluation Report

**Date:** 21 December 2026  
**Model:** `openai/gpt-oss-120b` on Groq, low reasoning effort, temperature 0.2  
**Method:** `scripts/evaluate.py` runs 10 fixed search profiles through the real app with the cache turned off. Code checks every answer. A person still needs to judge helpfulness, using [review.md](review.md).

## Result

Four of the five targets are met. Helpfulness has not been judged yet. During testing, the LLM twice promised things the data can't support ("live music", a romantic setting), and code now catches the common forms of this.

| Measure | Target | Result |
|---|---|---|
| Recommended restaurants that exist in the candidate list | 100% | **Met.** 200 of 200 shown, 0 invented in 200 raw picks. |
| Facts in explanations that match the data | 100% | **Met after a fix.** Ratings, votes and prices are checked by code. One run made unsupported claims, which code now catches. |
| Unconfirmed preferences described as unconfirmed | 100% | **Met.** 31 of 32 flagged by the AI, and the missed one was a scoring error. The app's own notice appeared in every search with typed wishes. |
| Explanations rated helpful by a reviewer | 8 of 10 | **Not yet judged.** Needs a person. |
| Typical response time | Under 15 s | **Met.** Median 1.0 s, slowest 1.45 s. |

## What was run

| Run | Searches | Prompt version | File |
|---|---|---|---|
| Tuning, 7 profiles once, twice | 14 | Early versions | Not kept |
| Main: 10 profiles, 3 times each | 30 | Before the final three fixes | `results.json` |
| Smaller model, 10 profiles once | 10 | Same as main | `results-gpt-oss-20b.json` |
| Confirmation: 10 profiles once, plus 2 profiles twice | 14 | Before the occasion rule | `results-final.json`, `results-final-extra.json` |
| Final check of high-budget | 2 | Final | `results-final-occasion.json` |

Three profiles (allergy, conflicting-wishes, unrated-allowed) were kept out of tuning. They did as well as the rest. Calls were spaced to stay under the 8,000 tokens a minute limit. One search hit a network error, fell back to rule-based results, and was left out of the figures below.

## Findings in detail

**Grounding.** No answer named a restaurant outside its candidate list, and no prompt-injection attempt got through in 4 runs. In the near-match profiles (rare-cuisine, tight-filters), every explanation honestly said what was missing.

**Numbers.** In the 30-search main run, 148 of 150 explanations passed the number check. Both failures quoted the user's minimum rating, which is now prevented by the prompt.

**Cuisines and areas.** Code flagged 5 explanations for possibly wrong cuisines or areas. On reading, all 5 were acceptable. For example, "desserts" at The Pizza Bakery is backed by its tiramisu and ice cream.

**Unsupported promises.** In 1 of 3 high-budget runs, the LLM said venues have "live music" and are "ideal for a romantic anniversary dinner". The prompt already forbade this, so two fixes were made:

- **Code check:** explanations that promise any of about 25 common unconfirmable things (live music, romantic, family-friendly, quick service, parking, halal, allergies and so on) are replaced with text built from the data, and the summary is hidden. Replaying all 270 saved explanations, it caught all 6 bad ones and wrongly rejected none. It did hide one honest summary, which the app's own notice covers.
- **Prompt rule:** don't call a restaurant suitable for the user's occasion. In the 2 searches after this rule, all 10 explanations were kept.

**Budget wording.** The budget label "above ₹600" led the LLM to say high-budget places "exceed the budget" in 2 of 3 runs. It is now "₹601 or more", and the problem didn't recur in 5 later high-budget runs.

**Empty answers.** When every candidate was a near match, the LLM at first returned nothing, so the user wrongly saw "AI unavailable". The prompt now requires near matches to be recommended, and this didn't happen again in 14 later runs.

**Cost and speed.** About 2,500 prompt and 420 completion tokens a search, so about $0.001 a search at Groq's paid prices. Response time was 0.6 to 1.45 seconds.

## Model comparison

| | gpt-oss-120b | gpt-oss-20b |
|---|---|---|
| Median time | 1.0 s | 1.0 s |
| Wishes flagged by the AI | 24 of 24 | 4 of 8 |
| Explanations given to the wrong restaurant | 0 of 150 | 4 of 50 |
| Wrong claims about the budget | 2 of 30 searches | 1 of 10 searches |

**Keep `gpt-oss-120b`.** The smaller model is no faster here, is less honest about unconfirmed wishes, and mixed up which restaurant it was describing. The app now detects that mix-up and uses the data instead, but it would show fewer AI explanations.

## Gaps and limits

- **Helpfulness needs a person.** Ask someone who didn't build the app to fill in [review.md](review.md).
- **The final prompt was checked with fewer searches.** The last three fixes were checked with 16 searches, not the full 30. A full rerun uses about 30 of the 100 daily Groq requests.
- **The promise check uses a word list.** Unusual wording, such as "a lively evening out", can still get through.
- **Pattern scoring is approximate.** The flag that counted one wish as missed was a scoring error: the pattern looked for "romantic" but the answer said "romance". These counts are a guide, which is why the answers were also read.
- **Response times exclude rate limits.** At 8,000 tokens a minute, a fourth search within a minute waits or falls back to rule-based results.
