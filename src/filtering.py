"""Turn user preferences into a short, scored list of candidates."""

import numpy as np
import pandas as pd

from src.config import Settings
from src.models import BudgetTier, Candidate, Filter, FilterResult, UserPreferences
from src.store import RestaurantStore, normalize

RATING_WEIGHT, VOTES_WEIGHT, CUISINE_WEIGHT = 0.5, 0.3, 0.2

# Fixed scales, so a restaurant's score never depends on the other matches.
# Nearly all ratings are above 2.5. Starting at 0 would squeeze them together
# and let popular but mediocre places outrank better ones.
RATING_FLOOR, RATING_CEILING = 2.5, 5.0
VOTES_CEILING = 20_000

RATING_STEP = 0.5

WIDER_BUDGET = {
    BudgetTier.LOW: {BudgetTier.LOW, BudgetTier.MEDIUM},
    BudgetTier.MEDIUM: {BudgetTier.LOW, BudgetTier.MEDIUM, BudgetTier.HIGH},
    BudgetTier.HIGH: {BudgetTier.MEDIUM, BudgetTier.HIGH},
}


def get_candidates(
    store: RestaurantStore, preferences: UserPreferences, settings: Settings
) -> FilterResult:
    """Return up to `settings.max_candidates` restaurants, best first.

    Filters are relaxed one at a time, in the order of `Filter`, only until there
    are enough results. Every near match records which filters it misses.

    Raises UnknownValueError if the location or a cuisine is not in the data.
    """
    location = store.resolve_location(preferences.location)
    cuisines = store.resolve_cuisines(preferences.cuisines)
    pool = add_scores(store.in_location(location), cuisines)

    unrated = pool["rating"].isna() & preferences.include_unrated
    rating = pool["rating"].fillna(-1)
    lowest_rating = round(max(preferences.min_rating - RATING_STEP, 0), 2)

    strict = pd.DataFrame(
        {
            Filter.CUISINE: pool["cuisine_match"] > 0,
            Filter.RATING: (rating >= preferences.min_rating) | unrated,
            Filter.BUDGET: pool["budget_tier"] == preferences.budget,
        }
    )
    relaxed = pd.DataFrame(
        {
            Filter.CUISINE: True,
            Filter.RATING: (rating >= lowest_rating) | unrated,
            Filter.BUDGET: pool["budget_tier"].isin(WIDER_BUDGET[preferences.budget]),
        },
        index=pool.index,
    )

    # Level 0 is an exact match; level n needs the first n filters relaxed.
    level = pd.Series(len(Filter) + 1, index=pool.index)
    for step in range(len(Filter), -1, -1):
        passes = pd.Series(True, index=pool.index)
        for position, name in enumerate(Filter):
            passes &= (relaxed if position < step else strict)[name]
        level[passes] = step

    ranked = (
        pool.assign(level=level, rated=pool["rating"].notna(), chain=pool["name"].map(normalize))
        .query("level <= @steps", local_dict={"steps": len(Filter)})
        .sort_values(
            ["level", "rated", "score", "votes", "id"], ascending=[True, False, False, False, True]
        )
        .drop_duplicates("chain")  # one outlet per chain
    )
    for step in range(len(Filter) + 1):
        chosen = ranked[ranked["level"] <= step]
        if len(chosen) >= preferences.top_k:
            break
    chosen = chosen.head(settings.max_candidates)

    candidates = [
        Candidate(
            restaurant=restaurant,
            score=round(float(score), 4),
            unmet=[name for name in Filter if not strict.at[row, name]],
        )
        for restaurant, row, score in zip(
            store.get_by_ids(chosen["id"]), chosen.index, chosen["score"]
        )
    ]
    relaxed_filters = [
        name for name in Filter if any(name in candidate.unmet for candidate in candidates)
    ]
    result = FilterResult(candidates=candidates, relaxed_filters=relaxed_filters, notices=[])
    result.notices = build_notices(result, location, cuisines, preferences, lowest_rating)
    return result


def add_scores(pool: pd.DataFrame, cuisines: list[str]) -> pd.DataFrame:
    """Add `cuisine_match` (share of requested cuisines offered) and `score`."""
    wanted = set(cuisines)
    if wanted:
        match = pool["cuisines"].map(lambda offered: len(wanted & set(offered)) / len(wanted))
    else:
        match = pd.Series(1.0, index=pool.index)  # no preference, so everything matches

    rating = (pool["rating"].astype("float64") - RATING_FLOOR) / (RATING_CEILING - RATING_FLOOR)
    votes = np.log1p(pool["votes"]) / np.log1p(VOTES_CEILING)
    score = (
        RATING_WEIGHT * rating.clip(0, 1).fillna(0)
        + VOTES_WEIGHT * votes.clip(0, 1)
        + CUISINE_WEIGHT * match
    )
    return pool.assign(cuisine_match=match.astype("float64"), score=score)


def build_notices(
    result: FilterResult,
    location: str,
    cuisines: list[str],
    preferences: UserPreferences,
    lowest_rating: float,
) -> list[str]:
    if not result.candidates:
        return [
            f"No restaurants in {location} came close to your choices. "
            "Try a nearby area, a lower rating or a different budget."
        ]
    if not result.relaxed_filters:
        return []

    exact = result.exact_count
    found = {0: "No restaurant matched", 1: "Only 1 restaurant matched"}.get(
        exact, f"Only {exact} restaurants matched"
    )
    notices = [f"{found} everything you asked for, so we added near matches."]
    if Filter.CUISINE in result.relaxed_filters:
        notices.append(f"Some near matches do not serve {' or '.join(cuisines)}.")
    if Filter.RATING in result.relaxed_filters:
        notices.append(
            f"Some near matches are rated below {preferences.min_rating:g} "
            f"(but at least {lowest_rating:g})."
        )
    if Filter.BUDGET in result.relaxed_filters:
        tiers = {
            candidate.restaurant.budget_tier
            for candidate in result.candidates
            if Filter.BUDGET in candidate.unmet
        }
        order = list(BudgetTier)
        wanted = order.index(preferences.budget)
        if any(order.index(tier) > wanted for tier in tiers):
            notices.append("Some near matches cost more than your budget.")
        if any(order.index(tier) < wanted for tier in tiers):
            notices.append("Some near matches are cheaper than the budget you chose.")
    return notices
