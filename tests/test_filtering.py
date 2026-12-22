"""Phase 2 tests. IDs refer to `edge cases.md`."""

import pandas as pd
import pytest
from pydantic import ValidationError

from src.config import Settings
from src.filtering import get_candidates
from src.ingestion.preprocess import area_group, budget_tier
from src.models import Filter, Restaurant, UserPreferences
from src.store import RestaurantStore, StoreError, UnknownValueError


def make_store(*changes: dict) -> RestaurantStore:
    """Build a store of restaurants that match `search()` unless changed."""
    rows = []
    for number, change in enumerate(changes, start=1):
        row = {
            "id": number,
            "name": f"R{number}",
            "address": "Main Road",
            "city": "Bangalore",
            "location": "Indiranagar",
            "cuisines": ["Italian"],
            "rating": 4.0,
            "votes": 100,
            "cost_for_two": 500,
            "rest_type": "Cafe",
            "listing_types": ["Dine-out"],
            "dish_liked": [],
            "online_order": True,
            "book_table": False,
        } | change
        row["area_group"] = area_group(row["location"])
        row["budget_tier"] = budget_tier(row["cost_for_two"], Settings())
        rows.append(row)
    frame = pd.DataFrame(rows)[list(Restaurant.model_fields)]
    return RestaurantStore(frame.astype({"rating": "Float64", "cost_for_two": "Int64"}))


def search(store: RestaurantStore, **changes):
    defaults = {"location": "Indiranagar", "budget": "medium", "cuisines": ["Italian"], "top_k": 1}
    return get_candidates(store, UserPreferences(**defaults | changes), Settings())


def names(result) -> list[str]:
    return [candidate.restaurant.name for candidate in result.candidates]


# Preferences


def test_defaults():
    preferences = UserPreferences(location=" BTM ", budget="low", extra_preferences="   ")
    assert preferences.location == "BTM"
    assert (preferences.min_rating, preferences.top_k) == (3.5, 5)
    assert preferences.cuisines == []
    assert preferences.extra_preferences == ""
    assert not preferences.include_unrated


@pytest.mark.parametrize(
    "bad",
    [
        {"location": "  "},
        {"budget": "cheap"},
        {"min_rating": -0.1},
        {"min_rating": 5.1},
        {"min_rating": float("nan")},
        {"min_rating": "good"},
        {"top_k": 0},
        {"top_k": 11},
        {"extra_preferences": "x" * 301},
        {"unknown": 1},
    ],
)
def test_F04_F05_F08_invalid_preferences_are_rejected(bad):
    with pytest.raises(ValidationError, match=next(iter(bad))):
        UserPreferences(**{"location": "BTM", "budget": "low"} | bad)


# Locations and cuisines


def test_F01_unknown_city_says_bangalore_only():
    with pytest.raises(UnknownValueError, match="covers only Bangalore"):
        search(make_store({}), location="Delhi")


@pytest.mark.parametrize("city", ["Bangalore", "bengaluru"])
def test_F02_city_searches_all_areas(city):
    store = make_store({}, {"location": "BTM"})
    assert len(search(store, location=city).candidates) == 2


def test_F03_location_ignores_case_and_spacing_and_suggests_for_typos():
    store = make_store({"location": "Koramangala 5th Block"}, {"location": "HSR"}, {"location": "HBR Layout"})
    assert names(search(store, location="  koramangala  5TH block")) == ["R1"]
    with pytest.raises(UnknownValueError) as error:
        store.resolve_location("koramangla")
    assert "Koramangala" in error.value.suggestions
    with pytest.raises(UnknownValueError) as error:
        store.resolve_location("HSR Layout")
    assert error.value.suggestions[0] == "HSR"


def test_area_group_matches_all_blocks_but_a_block_matches_only_itself():
    store = make_store(
        {"location": "Koramangala"},
        {"location": "Koramangala 1st Block"},
        {"location": "Koramangala 5th Block"},
        {},
    )
    assert sorted(names(search(store, location="Koramangala"))) == ["R1", "R2", "R3"]
    assert names(search(store, location="Koramangala 5th Block")) == ["R3"]


def test_F07_unknown_cuisine_is_rejected_and_related_ones_are_not_merged():
    store = make_store({}, {"cuisines": ["Pizza"]})
    with pytest.raises(UnknownValueError, match="Klingon"):
        search(store, cuisines=["Klingon"])
    assert names(search(store, cuisines=["italian", "Italian"])) == ["R1"]


# Each filter alone


def test_F06_no_cuisine_means_any_cuisine():
    result = search(make_store({}, {"cuisines": ["Thai"]}), cuisines=[])
    assert len(result.candidates) == result.exact_count == 2


def test_cuisine_filter_needs_one_of_the_requested_cuisines():
    store = make_store({"cuisines": ["Thai"]}, {"cuisines": ["Thai", "Italian"]}, {"cuisines": ["Cafe"]})
    assert names(search(store, cuisines=["Italian", "Thai"])) == ["R2", "R1"]


def test_rating_filter_includes_the_boundary():
    assert names(search(make_store({"rating": 3.9}, {"rating": 4.0}), min_rating=4.0)) == ["R2"]


@pytest.mark.parametrize(
    ("budget", "expected"),
    [("low", ["R1"]), ("medium", ["R2", "R3"]), ("high", ["R4"])],
)
def test_budget_boundaries(budget, expected):
    store = make_store(*({"cost_for_two": cost} for cost in (300, 301, 600, 601)))
    assert names(search(store, budget=budget)) == expected


def test_F21_unknown_cost_is_never_returned():
    assert search(make_store({"cost_for_two": None})).candidates == []


# Relaxing


def test_exact_matches_are_not_relaxed():
    result = search(make_store({}, {"cuisines": ["Thai"], "rating": 4.9}))
    assert names(result) == ["R1"]
    assert result.relaxed_filters == result.notices == []


def test_relaxation_order_is_cuisine_then_rating_then_budget():
    store = make_store(
        {"cost_for_two": 900},
        {"rating": 3.2},
        {"cuisines": ["Thai"]},
        {"cuisines": ["Thai"], "rating": 2.9},
    )
    expected = [(["R3"], ["cuisine"]), (["R3", "R2"], ["cuisine", "rating"])]
    expected.append((["R3", "R2", "R1"], ["cuisine", "rating", "budget"]))
    for top_k, (found, relaxed) in enumerate(expected, start=1):
        result = search(store, top_k=top_k)
        assert names(result) == found
        assert result.relaxed_filters == relaxed


def test_F09_exact_matches_come_first_and_near_matches_are_labelled():
    store = make_store({"rating": 3.5, "votes": 1}, {"cuisines": ["Thai"], "rating": 4.9, "votes": 9000})
    result = search(store, top_k=5)
    assert names(result) == ["R1", "R2"]
    assert [candidate.unmet for candidate in result.candidates] == [[], [Filter.CUISINE]]
    assert result.exact_count == 1
    assert "Only 1 restaurant matched" in result.notices[0]


def test_F14_dropped_cuisine_is_explained():
    store = make_store({"cuisines": ["Thai"]}, {"location": "BTM"})
    assert "do not serve Italian" in " ".join(search(store).notices)


@pytest.mark.parametrize(
    ("budget", "expected"),
    [("low", {250, 500}), ("medium", {250, 500, 900}), ("high", {500, 900})],
)
def test_F12_budget_widens_by_one_tier(budget, expected):
    store = make_store(*({"cost_for_two": cost} for cost in (250, 500, 900)))
    result = search(store, budget=budget, top_k=5)
    assert {candidate.restaurant.cost_for_two for candidate in result.candidates} == expected
    notices = " ".join(result.notices)
    assert ("cost more" in notices) == (budget != "high")
    assert ("cheaper" in notices) == (budget != "low")


def test_F13_rating_five_relaxes_to_four_and_a_half():
    assert names(search(make_store({"rating": 4.5}, {"rating": 4.4}), min_rating=5)) == ["R1"]


def test_F10_no_matches_gives_advice():
    result = search(make_store({"rating": 2.0}))
    assert result.candidates == []
    assert "No restaurants in Indiranagar" in result.notices[0]


# Scoring and limits


def test_F15_zero_votes_do_not_break_scoring():
    assert search(make_store({"votes": 0})).candidates[0].score > 0


def test_F16_unrated_are_optional_and_rank_last():
    store = make_store({"rating": None, "votes": 5000}, {"rating": 3.5, "votes": 0})
    assert names(search(store, top_k=5)) == ["R2"]
    result = search(store, include_unrated=True)
    assert names(result) == ["R2", "R1"]
    assert result.candidates[1].restaurant.rating is None


def test_F17_few_votes_do_not_beat_many_but_quality_still_wins():
    few_votes = make_store({"rating": 4.8, "votes": 12}, {"rating": 4.5, "votes": 3000})
    assert names(search(few_votes)) == ["R2", "R1"]
    mediocre = make_store({"rating": 3.5, "votes": 5000}, {"rating": 4.5, "votes": 100})
    assert names(search(mediocre)) == ["R2", "R1"]


def test_F18_one_outlet_per_chain():
    store = make_store({"name": "Domino's"}, {"name": "domino's", "rating": 4.4}, {})
    assert names(search(store)) == ["domino's", "R3"]


def test_F19_at_most_25_candidates():
    result = search(make_store(*({"votes": votes} for votes in range(40))))
    assert len(result.candidates) == 25
    assert result.candidates[0].restaurant.votes == 39


def test_F20_ties_are_broken_the_same_way_every_time():
    store = make_store({"id": 3}, {"id": 1}, {"id": 2})
    assert [candidate.restaurant.id for candidate in search(store).candidates] == [1, 2, 3]


def test_score_does_not_depend_on_other_restaurants():
    alone = search(make_store({})).candidates[0].score
    together = search(make_store({}, {"rating": 4.9, "votes": 9000})).candidates[1].score
    assert alone == together


# Store


def test_store_round_trip(tmp_path):
    path = tmp_path / "restaurants.parquet"
    make_store({"rest_type": None, "rating": None}, {}).restaurants.to_parquet(path)
    store = RestaurantStore.load(path)
    second, first = store.get_by_ids([2, 1])
    assert (second.name, first.name) == ("R2", "R1")
    assert first.rating is None and first.rest_type is None
    assert first.cuisines == ["Italian"]
    assert store.get_locations() == ["Bangalore", "Indiranagar"]
    assert store.get_cuisines() == ["Italian"]
    with pytest.raises(KeyError):
        store.get_by_ids([99])


def test_R15_missing_or_damaged_data_says_how_to_fix_it(tmp_path):
    path = tmp_path / "restaurants.parquet"
    with pytest.raises(StoreError, match="build_dataset.py"):
        RestaurantStore.load(path)
    path.write_bytes(b"damaged")
    with pytest.raises(StoreError, match="build_dataset.py"):
        RestaurantStore.load(path)
