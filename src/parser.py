"""Check the LLM's ranking against the data before anyone sees it."""

import re

from src.fallback import explain
from src.llm.base import LLMError
from src.models import Candidate, LLMRanking, Recommendation, Restaurant

MAX_TEXT_LENGTH = 400

NUMBER = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?")
# Numbers that are not claims: "4.1/5", "out of 5", "for 2", "5th Block"
HARMLESS_NUMBERS = re.compile(
    r"(?:/\s*5|\bout of 5|\bfor 2)\b(?!\.\d)|\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE
)

# Common wishes that no field in the data can confirm. Other wording can still get through.
UNCONFIRMABLE = re.compile(
    r"\b(live (music|band)|romantic|anniversary|date night|quiet|peaceful"
    r"|(family|kid|child|pet)[- ]friendly|(families|kids|children)"
    r"|(quick|fast|prompt|speedy)[- ]service|parking|wi-?fi|wheelchair|outdoor seating"
    r"|halal|vegan|gluten|jain|allerg\w*|(nut|peanut|dairy)[- ]free"
    r"|late[- ]night|open(s|ing)? late|24/7)\b",
    re.IGNORECASE,
)
DOUBT = re.compile(
    r"\b(not|cannot|unconfirmed|unverified|verify|check|confirm directly)\b|n't\b"
    r"|\bno (data|information|details)\b",
    re.IGNORECASE,
)


class ParseError(LLMError):
    """Nothing in the LLM's ranking could be used."""


def parse_ranking(
    ranking: LLMRanking, candidates: list[Candidate], top_k: int
) -> tuple[list[Recommendation], str | None]:
    """Turn a ranking into at most `top_k` recommendations and a summary.

    Candidates are numbered from 1, as in the prompt. Unknown and repeated numbers
    are dropped, and gaps are filled in score order. Exact matches always come
    before near matches. The summary is None if it cannot be trusted.

    Raises ParseError if the ranking has no valid candidate.
    """
    explanations: dict[int, str] = {}
    for item in ranking.recommendations:
        if 1 <= item.id <= len(candidates):
            explanations.setdefault(item.id, item.explanation)
    if not explanations:
        raise ParseError("The LLM recommended no restaurant from the candidate list.")

    def is_near(number: int) -> bool:
        return bool(candidates[number - 1].unmet)

    chosen = sorted(explanations, key=is_near)[:top_k]
    unused = [number for number in range(1, len(candidates) + 1) if number not in explanations]
    chosen = sorted(chosen + unused[: top_k - len(chosen)], key=is_near)

    recommendations = []
    for rank, number in enumerate(chosen, start=1):
        candidate = candidates[number - 1]
        restaurant = candidate.restaurant
        text = shorten(explanations.get(number, ""))
        others = [other.restaurant for other in candidates if other is not candidate]
        trusted = (
            bool(text)
            and numbers_match(text, [restaurant])
            and not mentions(text, others, [restaurant])  # may describe the wrong restaurant
            and not overclaims(text, [restaurant])
        )
        recommendations.append(
            Recommendation(
                rank=rank,
                restaurant=restaurant,
                explanation=text if trusted else explain(restaurant),
                ai_explanation=trusted,
                unmet=candidate.unmet,
            )
        )

    shown = [item.restaurant for item in recommendations]
    hidden = [
        candidate.restaurant
        for number, candidate in enumerate(candidates, start=1)
        if number not in chosen
    ]
    invented = any(not 1 <= item.id <= len(candidates) for item in ranking.recommendations)
    summary = shorten(ranking.summary)
    if (
        invented
        or not numbers_match(summary, shown)
        or mentions(summary, hidden, shown)
        or overclaims(summary, shown)
    ):
        summary = ""
    return recommendations, summary or None


def numbers_match(text: str, restaurants: list[Restaurant]) -> bool:
    """Whether every number in the text is a rating, vote count or cost of these restaurants."""
    facts = {
        float(value)
        for restaurant in restaurants
        for value in (restaurant.rating, restaurant.votes, restaurant.cost_for_two)
        if value is not None
    }
    # Names, areas and dishes may contain numbers of their own, such as "1947".
    labels = [
        label
        for restaurant in restaurants
        for label in (restaurant.name, restaurant.location, *restaurant.dish_liked)
    ]
    text = HARMLESS_NUMBERS.sub(" ", remove(text, labels))
    return all(float(number.replace(",", "")) in facts for number in NUMBER.findall(text))


def mentions(text: str, unwanted: list[Restaurant], allowed: list[Restaurant]) -> bool:
    """Whether the text names an unwanted restaurant."""
    text = remove(text, [restaurant.name for restaurant in allowed])
    return remove(text, [restaurant.name for restaurant in unwanted]) != text


def overclaims(text: str, restaurants: list[Restaurant]) -> bool:
    """Whether the text promises something like "live music" that the data cannot confirm.

    A clause that expresses doubt is fine, and so is a term from a restaurant's own row.
    """
    labels = [
        label
        for restaurant in restaurants
        for label in (restaurant.name, *restaurant.cuisines, *restaurant.dish_liked)
    ]
    return any(
        UNCONFIRMABLE.search(clause) and not DOUBT.search(clause)
        for clause in clauses(remove(text, labels))
    )


def clauses(text: str) -> list[str]:
    """Split into sentences and clauses, with plain hyphens and apostrophes."""
    text = text.replace("\u2011", "-").replace("\u2010", "-").replace("\u2019", "'")
    return [part for part in re.split(r"(?<=[.!?;])\s+", text) if part]


def remove(text: str, labels: list[str]) -> str:
    """Replace whole-word uses of the labels with a space, longest first."""
    for label in sorted(labels, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(label)}(?!\w)", " ", text, flags=re.I)
    return text


def shorten(text: str) -> str:
    """Tidy the text and cut it at a sentence end if it is too long."""
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    if len(text) <= MAX_TEXT_LENGTH:
        return text
    cut = text[:MAX_TEXT_LENGTH]
    ends = [match.end() for match in re.finditer(r"[.!?](?=\s)", cut)]
    return cut[: ends[-1]] if ends else cut.rsplit(" ", 1)[0] + "…"
