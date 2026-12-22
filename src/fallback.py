"""Rule-based ranking and explanations, without the LLM."""

from src.models import Candidate, Recommendation, Restaurant

FALLBACK_NOTICE = (
    "AI recommendations are unavailable right now, so these are ranked by rating, "
    "popularity and cuisine match."
)


def rank_by_score(candidates: list[Candidate], top_k: int) -> list[Recommendation]:
    """Take the best candidates, which filtering has already put in order."""
    return [
        Recommendation(
            rank=rank,
            restaurant=candidate.restaurant,
            explanation=explain(candidate.restaurant),
            ai_explanation=False,
            unmet=candidate.unmet,
        )
        for rank, candidate in enumerate(candidates[:top_k], start=1)
    ]


def explain(restaurant: Restaurant) -> str:
    """Describe a restaurant from its known facts, leaving out missing ones."""
    if restaurant.rating is None:
        facts = ["Not yet rated"]
    elif restaurant.votes:
        votes = "vote" if restaurant.votes == 1 else "votes"
        facts = [f"Rated {restaurant.rating:.1f} from {restaurant.votes:,} {votes}"]
    else:
        facts = [f"Rated {restaurant.rating:.1f}"]
    facts.append(f"serves {', '.join(restaurant.cuisines)}")
    if restaurant.cost_for_two is not None:
        facts.append(f"about ₹{restaurant.cost_for_two:,} for two")
    if restaurant.dish_liked:
        facts.append(f"known for {', '.join(restaurant.dish_liked[:3])}")
    return "; ".join(facts) + "."
