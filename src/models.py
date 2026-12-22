"""Shared data types."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class BudgetTier(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Restaurant(BaseModel):
    """One restaurant, with the same fields as a row of the processed file."""

    id: int
    name: str
    address: str
    city: str
    location: str
    area_group: str  # e.g. "Koramangala" for "Koramangala 5th Block"
    cuisines: list[str] = Field(min_length=1)
    rating: float | None = Field(ge=0, le=5)  # None means not yet rated
    votes: int = Field(ge=0)
    cost_for_two: int | None = Field(gt=0)
    budget_tier: BudgetTier | None
    rest_type: str | None
    listing_types: list[str]
    dish_liked: list[str]
    online_order: bool | None
    book_table: bool | None


class UserPreferences(BaseModel):
    """What the user asked for. The store checks that places and cuisines exist."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    location: str = Field(min_length=1)
    budget: BudgetTier
    cuisines: list[str] = []  # empty means any cuisine
    min_rating: float = Field(default=3.5, ge=0, le=5, allow_inf_nan=False)
    extra_preferences: str = Field(default="", max_length=300)
    top_k: int = Field(default=5, ge=1, le=10)
    include_unrated: bool = False


class Filter(StrEnum):
    """Filters that can be relaxed, in the order they are relaxed."""

    CUISINE = "cuisine"
    RATING = "rating"
    BUDGET = "budget"


class Candidate(BaseModel):
    restaurant: Restaurant
    score: float
    unmet: list[Filter]  # filters this restaurant misses; empty means an exact match


class FilterResult(BaseModel):
    candidates: list[Candidate]  # best first, exact matches before near matches
    relaxed_filters: list[Filter]
    notices: list[str]  # plain-language explanation of what was relaxed

    @property
    def exact_count(self) -> int:
        return sum(not candidate.unmet for candidate in self.candidates)


class RankedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")  # required by Groq's strict mode

    id: int  # candidate number in the prompt, not the restaurant ID
    explanation: str


class LLMRanking(BaseModel):
    """What the LLM returns. Its contents are unverified until parsed."""

    model_config = ConfigDict(extra="forbid")

    recommendations: list[RankedItem]  # best first
    summary: str


class Recommendation(BaseModel):
    rank: int
    restaurant: Restaurant  # always from the store, never from the LLM
    explanation: str
    ai_explanation: bool  # False when the explanation is built from the data
    unmet: list[Filter]  # filters this restaurant misses; empty means an exact match


class RecommendationResult(BaseModel):
    recommendations: list[Recommendation]  # best first; empty when nothing matched
    summary: str | None
    relaxed_filters: list[Filter]
    notices: list[str]  # about relaxed filters, unconfirmed wishes and the fallback
    used_fallback: bool  # True when the LLM failed and the score decided the order
