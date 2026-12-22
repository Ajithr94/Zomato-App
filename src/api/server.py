"""Web API for the recommender (Phase 7). Vercel runs this as one Python function.

The static front end in public/ calls these endpoints from the same domain, so no CORS
headers are set. Never log the API key or the user's free text.
"""

import logging
from functools import cache
from typing import Literal, NamedTuple

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from src.cache import RankingCache
from src.config import Settings, load_settings
from src.fallback import FALLBACK_NOTICE
from src.ingestion.preprocess import CITY
from src.llm.groq_client import GroqClient
from src.models import BudgetTier, Recommendation, RecommendationResult, UserPreferences
from src.prompt import describe_budget
from src.recommender import UNCONFIRMED_NOTICE, recommend
from src.store import RestaurantStore, StoreError, UnknownValueError

logging.basicConfig(format="%(levelname)s: %(message)s")
logging.getLogger("src").setLevel(logging.INFO)
logger = logging.getLogger(__name__)

MAX_CUISINES = 20  # the form offers far fewer; this only stops oversized requests


class Resources(NamedTuple):
    """Loaded once per running instance and shared by its requests."""

    settings: Settings
    store: RestaurantStore
    client: GroqClient
    cache: RankingCache


@cache
def load_resources() -> Resources:
    settings = load_settings()
    return Resources(settings, RestaurantStore.load(), GroqClient(settings), RankingCache())


def get_resources() -> Resources:
    try:
        return load_resources()
    except StoreError as error:
        logger.error("Restaurant data unavailable: %s", error)
        raise HTTPException(503, "Restaurant data is not available on this server.") from None


class Notice(BaseModel):
    kind: Literal["relaxed", "unconfirmed", "fallback"]
    text: str


class RestaurantOut(BaseModel):
    rank: int
    id: str  # as text: the IDs are larger than JavaScript numbers can hold exactly
    name: str
    location: str
    rest_type: str | None
    cuisines: list[str]
    rating: float | None
    votes: int
    cost_for_two: int | None
    explanation: str
    ai_explanation: bool  # False when the explanation is built from the data
    unmet: list[str]  # filters this restaurant misses; empty means an exact match


class RecommendationsOut(BaseModel):
    summary: str | None
    relaxed_filters: list[str]
    notices: list[Notice]
    used_fallback: bool
    recommendations: list[RestaurantOut]


class BudgetOut(BaseModel):
    value: BudgetTier
    label: str  # "Medium"
    range: str  # "₹301–600"


app = FastAPI(
    title="Bangalore Bites API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)


@app.get("/api/health")
def health(resources: Resources = Depends(get_resources)) -> dict:
    return {"status": "ok", "restaurants": len(resources.store.restaurants)}


@app.get("/api/meta/locations")
def locations(resources: Resources = Depends(get_resources)) -> dict:
    return {"city": CITY, "locations": resources.store.get_locations()}


@app.get("/api/meta/cuisines")
def cuisines(resources: Resources = Depends(get_resources)) -> dict:
    return {"cuisines": resources.store.get_cuisines()}


@app.get("/api/meta/budgets")
def budgets(resources: Resources = Depends(get_resources)) -> dict:
    return {"budgets": [budget_out(tier, resources.settings) for tier in BudgetTier]}


@app.post("/api/recommendations")
def recommendations(
    preferences: UserPreferences, resources: Resources = Depends(get_resources)
) -> RecommendationsOut:
    if len(preferences.cuisines) > MAX_CUISINES:
        raise HTTPException(422, f"Choose at most {MAX_CUISINES} cuisines.")
    try:
        result = recommend(
            resources.store, resources.client, preferences, resources.settings, resources.cache
        )
    except UnknownValueError as error:
        raise HTTPException(400, str(error)) from None
    return to_output(result)


def budget_out(tier: BudgetTier, settings: Settings) -> BudgetOut:
    detail = describe_budget(tier, settings)  # "medium (₹301-600 for two)"
    rupees = detail[detail.index("(") + 1 : detail.rindex(" for two")]
    return BudgetOut(value=tier, label=tier.value.capitalize(), range=rupees.replace("-", "–"))


def to_output(result: RecommendationResult) -> RecommendationsOut:
    return RecommendationsOut(
        summary=result.summary,
        relaxed_filters=[str(item) for item in result.relaxed_filters],
        notices=[Notice(kind=notice_kind(text), text=text) for text in result.notices],
        used_fallback=result.used_fallback,
        recommendations=[restaurant_out(item) for item in result.recommendations],
    )


def notice_kind(text: str) -> str:
    if text == FALLBACK_NOTICE:
        return "fallback"
    if text == UNCONFIRMED_NOTICE:
        return "unconfirmed"
    return "relaxed"


def restaurant_out(item: Recommendation) -> RestaurantOut:
    restaurant = item.restaurant  # facts always come from the store, never the LLM
    return RestaurantOut(
        rank=item.rank,
        id=str(restaurant.id),
        name=restaurant.name,
        location=restaurant.location,
        rest_type=restaurant.rest_type,
        cuisines=restaurant.cuisines,
        rating=restaurant.rating,
        votes=restaurant.votes,
        cost_for_two=restaurant.cost_for_two,
        explanation=item.explanation,
        ai_explanation=item.ai_explanation,
        unmet=[str(missed) for missed in item.unmet],
    )
