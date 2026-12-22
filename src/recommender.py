"""Run the full flow: filter, ask the LLM, check the answer, fall back if needed."""

import logging
import time

from src.cache import RankingCache
from src.config import Settings
from src.fallback import FALLBACK_NOTICE, rank_by_score
from src.filtering import get_candidates
from src.llm.base import LLMClient, LLMError
from src.models import Candidate, Recommendation, RecommendationResult, UserPreferences
from src.parser import parse_ranking
from src.prompt import SYSTEM_PROMPT, build_user_prompt
from src.store import RestaurantStore

logger = logging.getLogger(__name__)

# Added by code because the LLM's own warning can be missing or hidden.
UNCONFIRMED_NOTICE = (
    "Our data cannot confirm everything you typed in your own words, such as allergies, diets, "
    "atmosphere or speed of service. Please check with the restaurant."
)


def recommend(
    store: RestaurantStore,
    client: LLMClient,
    preferences: UserPreferences,
    settings: Settings,
    cache: RankingCache | None = None,
) -> RecommendationResult:
    """Return ranked, explained restaurants.

    If the LLM gives no usable answer, the result is ranked by score instead and
    `used_fallback` is set. The LLM is not called if nothing matches.

    Raises UnknownValueError if the location or a cuisine is not in the data.
    """
    # One spelling and order, so equal searches share a cache entry.
    preferences = preferences.model_copy(
        update={
            "location": store.resolve_location(preferences.location),
            "cuisines": sorted(store.resolve_cuisines(preferences.cuisines)),
        }
    )
    found = get_candidates(store, preferences, settings)
    logger.info("Found %d candidates, %d exact", len(found.candidates), found.exact_count)

    recommendations, summary, used_fallback = [], None, False
    notices = list(found.notices)
    if found.candidates:
        if preferences.extra_preferences:
            notices.append(UNCONFIRMED_NOTICE)
        started = time.perf_counter()
        try:
            recommendations, summary = rank_with_llm(
                client, preferences, found.candidates, settings, cache
            )
        except LLMError as error:
            # LLMError messages never contain keys or user text. Its cause might.
            logger.warning(
                "Using rule-based ranking after %.1fs: %s", time.perf_counter() - started, error
            )
            recommendations = rank_by_score(found.candidates, preferences.top_k)
            used_fallback = True
            notices.append(FALLBACK_NOTICE)
    return RecommendationResult(
        recommendations=recommendations,
        summary=summary,
        relaxed_filters=found.relaxed_filters,
        notices=notices,
        used_fallback=used_fallback,
    )


def rank_with_llm(
    client: LLMClient,
    preferences: UserPreferences,
    candidates: list[Candidate],
    settings: Settings,
    cache: RankingCache | None,
) -> tuple[list[Recommendation], str | None]:
    """Ask the LLM, or reuse its earlier answer to exactly the same request."""
    user_prompt = build_user_prompt(preferences, candidates, settings)
    # The prompts hold the preferences and candidate data, and the settings hold the
    # model, so a change to any of them gives a new key.
    key = RankingCache.make_key(SYSTEM_PROMPT, user_prompt, settings.model_dump_json())
    ranking = cache.get(key) if cache else None
    if ranking:
        logger.info("Reused a cached ranking")
        return parse_ranking(ranking, candidates, preferences.top_k)

    ranking = client.rank(SYSTEM_PROMPT, user_prompt)
    parsed = parse_ranking(ranking, candidates, preferences.top_k)
    if cache:  # only reached when the answer was usable
        cache.put(key, ranking)
    return parsed
