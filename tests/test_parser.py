"""Phase 3 parser tests. IDs refer to `edge cases.md`."""

import pytest

from src.models import Filter, LLMRanking
from src.parser import MAX_TEXT_LENGTH, ParseError, parse_ranking
from tests.test_prompt import make_candidate

NAMES = ["Alpha", "Bravo", "Charlie", "Delta"]


@pytest.fixture
def candidates():
    return [make_candidate(id=100 + n, name=name) for n, name in enumerate(NAMES)]


def ranking(*items, summary="Good choices.") -> LLMRanking:
    """Items are candidate numbers, or (number, explanation) pairs."""
    pairs = [item if isinstance(item, tuple) else (item, "Nice pasta.") for item in items]
    return LLMRanking(
        recommendations=[{"id": id_, "explanation": text} for id_, text in pairs], summary=summary
    )


def names(recommendations) -> list[str]:
    return [item.restaurant.name for item in recommendations]


def test_numbers_map_back_to_restaurants_in_llm_order(candidates):
    result, summary = parse_ranking(ranking(3, 1), candidates, 2)
    assert names(result) == ["Charlie", "Alpha"]
    assert [item.rank for item in result] == [1, 2]
    assert [item.restaurant.id for item in result] == [102, 100]
    assert all(item.ai_explanation for item in result)
    assert summary == "Good choices."


def test_L09_invented_ids_are_dropped(candidates):
    result, _ = parse_ranking(ranking(0, -1, 5, 101, 2), candidates, 1)
    assert names(result) == ["Bravo"]
    assert result[0].rank == 1


def test_L09_only_invented_ids_is_an_error(candidates):
    for bad in (ranking(99), ranking()):
        with pytest.raises(ParseError):
            parse_ranking(bad, candidates, 2)


def test_L10_first_of_a_duplicate_is_kept(candidates):
    result, _ = parse_ranking(ranking((2, "First."), (2, "Second."), 1), candidates, 2)
    assert names(result) == ["Bravo", "Alpha"]
    assert result[0].explanation == "First."


def test_L11_gaps_are_filled_in_score_order_and_marked(candidates):
    result, _ = parse_ranking(ranking(3), candidates, 3)
    assert names(result) == ["Charlie", "Alpha", "Bravo"]
    assert [item.ai_explanation for item in result] == [True, False, False]


def test_L12_extra_results_are_cut(candidates):
    result, _ = parse_ranking(ranking(4, 3, 2, 1), candidates, 2)
    assert names(result) == ["Delta", "Charlie"]


def test_fewer_candidates_than_requested(candidates):
    result, _ = parse_ranking(ranking(1), candidates[:1], 5)
    assert names(result) == ["Alpha"]


def test_F09_exact_matches_stay_above_near_matches(candidates):
    candidates[2].unmet = candidates[3].unmet = [Filter.CUISINE]
    result, _ = parse_ranking(ranking(4, 2), candidates, 3)
    assert names(result) == ["Bravo", "Alpha", "Delta"]
    assert [item.unmet for item in result] == [[], [], [Filter.CUISINE]]


def test_L13_empty_explanation_uses_the_data(candidates):
    result, _ = parse_ranking(ranking((1, "  ")), candidates, 1)
    assert not result[0].ai_explanation
    assert result[0].explanation == (
        "Rated 4.3 from 1,204 votes; serves Italian, Cafe; about ₹500 for two; known for Pasta."
    )


def test_L13_long_explanation_is_cut_at_a_sentence(candidates):
    result, _ = parse_ranking(ranking((1, "Nice pasta here. " * 60)), candidates, 1)
    assert len(result[0].explanation) <= MAX_TEXT_LENGTH
    assert result[0].explanation.endswith("here.")


@pytest.mark.parametrize(
    "text",
    [
        "Rated 4.3/5 with 1,204 votes, ₹500 for two.",
        "Rated 4.3 out of 5 from 1204 votes; Rs. 500 for 2.",
        "A short walk inside the 5th Block.",
        "Lovely pasta.",
    ],
)
def test_L14_correct_numbers_are_kept(candidates, text):
    result, _ = parse_ranking(ranking((1, text)), candidates, 1)
    assert (result[0].explanation, result[0].ai_explanation) == (text, True)


@pytest.mark.parametrize(
    "text", ["Rated 4.5.", "Only ₹400 for two.", "Over 2,000 votes.", "Rated 5.", "Rated 4.3/5.5."]
)
def test_L14_wrong_numbers_use_the_data(candidates, text):
    result, _ = parse_ranking(ranking((1, text)), candidates, 1)
    assert not result[0].ai_explanation
    assert text not in result[0].explanation


def test_L14_another_restaurants_numbers_are_wrong(candidates):
    candidates[1] = make_candidate(name="Bravo", rating=3.9)
    result, _ = parse_ranking(ranking((1, "Rated 3.9.")), candidates, 1)
    assert not result[0].ai_explanation


def test_L14_numbers_in_a_name_are_allowed():
    candidate = make_candidate(name="1947")
    result, _ = parse_ranking(ranking((1, "1947 serves pasta.")), [candidate], 1)
    assert result[0].ai_explanation


def test_template_leaves_out_missing_facts():
    candidate = make_candidate(rating=None, votes=0, cost_for_two=None, dish_liked=[])
    result, _ = parse_ranking(ranking((1, "")), [candidate], 1)
    assert result[0].explanation == "Not yet rated; serves Italian, Cafe."


def test_explanation_of_another_restaurant_uses_the_data(candidates):
    result, _ = parse_ranking(ranking((1, "Bravo is lovely."), (2, "Bravo!")), candidates, 2)
    assert [item.ai_explanation for item in result] == [False, True]
    assert "Bravo" not in result[0].explanation


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("Pasta and live music, ideal for a romantic dinner.", False),
        ("Offers quick\u2011service pasta.", False),
        ("Halal pasta. Parking is not confirmed.", False),
        ("Nice pasta, though quick service isn\u2019t confirmed.", True),
        ("A casual dining place with quick bites.", True),
    ],
)
def test_L15_unsupported_promises_use_the_data(candidates, text, kept):
    result, summary = parse_ranking(ranking((1, text), summary=text), candidates, 1)
    assert result[0].ai_explanation == kept
    assert (summary is not None) == kept


def test_L15_terms_from_the_restaurants_own_row_are_allowed():
    candidate = make_candidate(name="Vegan Villa", dish_liked=["Vegan Cake"])
    result, _ = parse_ranking(ranking((1, "Vegan Villa serves vegan cake.")), [candidate], 1)
    assert result[0].ai_explanation


@pytest.mark.parametrize(
    ("picks", "summary"),
    [
        ((1, 2, 3), "Alpha and charlie are great."),  # Charlie was cut
        ((1, 99), "Alpha and Zulu are great."),  # 99 was invented
        ((1, 2), "All are rated 4.9."),  # wrong number
        ((1, 2), " "),
    ],
)
def test_L16_untrustworthy_summary_is_hidden(candidates, picks, summary):
    assert parse_ranking(ranking(*picks, summary=summary), candidates, 2)[1] is None


def test_L16_shown_name_containing_a_hidden_name_is_fine():
    candidates = [make_candidate(name="Truffles Cafe"), make_candidate(name="Truffles")]
    result = parse_ranking(ranking(1, summary="Truffles Cafe is great."), candidates, 1)
    assert result[1] == "Truffles Cafe is great."
