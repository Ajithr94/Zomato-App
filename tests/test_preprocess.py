"""Phase 1 tests. IDs refer to `edge cases.md`."""

import pandas as pd
import pytest

from scripts import build_dataset
from src.config import Settings
from src.ingestion import loader
from src.ingestion.preprocess import (
    area_group,
    budget_tier,
    clean_text,
    parse_cost,
    parse_rating,
    preprocess,
    split_list,
)
from src.models import Restaurant

BASE = {
    "name": "Jalsa",
    "address": "21st Main Road, Banashankari",
    "location": "Banashankari",
    "cuisines": "North Indian, Chinese",
    "rate": "4.1/5",
    "votes": 775,
    "approx_cost(for two people)": "800",
    "rest_type": "Casual Dining",
    "dish_liked": "Pasta",
    "listed_in(type)": "Buffet",
    "online_order": "Yes",
    "book_table": "No",
}


def build(*changes: dict) -> pd.DataFrame:
    raw = pd.DataFrame([BASE | change for change in changes], columns=loader.COLUMNS)
    return preprocess(raw, Settings())[0]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("4.1/5", 4.1),
        ("4.1 /5", 4.1),
        ("5/5", 5.0),
        ("NEW", None),
        ("-", None),
        ("", None),
        (None, None),
        (float("nan"), None),
        ("7.0/5", None),
    ],
)
def test_D07_D08_rating(text, expected):
    assert parse_rating(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1,200", 1200), ("40", 40), ("6,000", 6000), ("0", None), ("-5", None), ("abc", None), (None, None)],
)
def test_D09_D14_cost(text, expected):
    assert parse_cost(text) == expected


@pytest.mark.parametrize(
    ("cost", "expected"),
    [(300, "low"), (301, "medium"), (600, "medium"), (601, "high"), (None, None), (pd.NA, None)],
)
def test_D20_budget_boundaries(cost, expected):
    assert budget_tier(cost, Settings()) == expected


def test_D15_garbled_text_is_repaired():
    garbled = "Café"
    for _ in range(3):
        garbled = garbled.encode("utf-8").decode("latin-1")
    assert clean_text(garbled) == "Café"


@pytest.mark.parametrize("name", ["#refuel", "Maia - Eat | Bake | Mom", "Pathumma`s Kitchen"])
def test_D16_special_characters_are_kept(name):
    assert build({"name": name})["name"].item() == name


def test_D19_lists_are_tidied():
    assert split_list(" Cafe,, Tea , cafe,") == ["Cafe", "Tea"]
    assert split_list(None) == []


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("Koramangala 5th Block", "Koramangala"),
        ("Koramangala", "Koramangala"),
        ("ITPL Main Road, Whitefield", "Whitefield"),
        ("HBR Layout", "HBR Layout"),
        ("South Bangalore", "South Bangalore"),
    ],
)
def test_D25_D26_area_group(location, expected):
    assert area_group(location) == expected


def test_D10_rating_and_votes_come_from_same_rated_row():
    row = build(
        {"rate": "4.0/5", "votes": 50},
        {"rate": "4.4/5", "votes": 90},
        {"rate": "NEW", "votes": 500},
    ).iloc[0]
    assert (row["rating"], row["votes"]) == (4.4, 90)


def test_D11_row_order_does_not_change_the_result():
    changes = [
        {"rate": "4.0/5", "location": "BTM", "cuisines": "Cafe, Tea"},
        {"rate": "4.2/5", "location": "HSR", "cuisines": "Tea, Pizza"},
        {"rate": "4.2/5", "location": "HSR", "cuisines": "Cafe", "approx_cost(for two people)": "500"},
        {"name": "JALSA", "dish_liked": None},
    ]
    pd.testing.assert_frame_equal(build(*changes), build(*reversed(changes)))


def test_D12_blanks_are_filled_from_other_rows():
    row = build(
        {"votes": 900, "location": None, "cuisines": None, "approx_cost(for two people)": None},
        {"votes": 10},
    ).iloc[0]
    assert row["votes"] == 900
    assert row["location"] == "Banashankari"
    assert row["cuisines"] == ["North Indian", "Chinese"]
    assert row["cost_for_two"] == 800


def test_D13_lists_are_combined():
    row = build(
        {"votes": 900, "cuisines": "Cafe", "listed_in(type)": "Delivery"},
        {"votes": 10, "cuisines": "Cafe, Tea", "listed_in(type)": "Buffet"},
    ).iloc[0]
    assert row["cuisines"] == ["Cafe", "Tea"]
    assert row["listing_types"] == ["Delivery", "Buffet"]


def test_D21_small_spelling_differences_are_merged():
    assert len(build({}, {"name": "JALSA ", "address": "21st Main Road  Banashankari."})) == 1


def test_D22_chain_outlets_stay_separate():
    result = build({}, {"address": "100 Feet Road, Indiranagar"})
    assert len(result) == 2
    assert result["id"].is_unique


def test_D24_rows_without_required_fields_are_dropped_and_counted():
    raw = pd.DataFrame(
        [BASE, BASE | {"name": "A", "location": None}, BASE | {"name": "B", "cuisines": None}]
    )
    result, dropped = preprocess(raw, Settings())
    assert result["name"].tolist() == ["Jalsa"]
    assert dropped == {"name": 0, "location": 1, "cuisines": 1}


def test_D17_optional_fields_may_be_blank():
    row = build(
        {"rate": None, "approx_cost(for two people)": None, "rest_type": None, "dish_liked": None}
    ).iloc[0]
    assert pd.isna(row["rating"]) and pd.isna(row["cost_for_two"])
    assert pd.isna(row["budget_tier"]) and pd.isna(row["rest_type"])
    assert row["dish_liked"] == []


def test_id_does_not_depend_on_other_rows_or_changing_values():
    alone = build({})["id"].item()
    together = build({"name": "Other"}, {"rate": "3.0/5", "votes": 1})
    assert alone in set(together["id"])


def test_output_columns_match_the_model():
    result = build({})
    assert list(result) == list(Restaurant.model_fields)
    Restaurant.model_validate(result.iloc[0].to_dict())


def test_D03_missing_columns_are_named(tmp_path):
    path = tmp_path / "raw.parquet"
    pd.DataFrame([BASE]).drop(columns=["rate", "votes"]).to_parquet(path)
    with pytest.raises(loader.DataLoadError, match="rate, votes"):
        loader.read_raw([path])


def test_damaged_raw_file_is_reported(tmp_path):
    path = tmp_path / "raw.parquet"
    path.write_bytes(b"not parquet")
    with pytest.raises(loader.DataLoadError, match="damaged"):
        loader.read_raw([path])


def test_D01_download_failure_is_reported(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise ConnectionError("offline")

    monkeypatch.setattr(loader, "hf_hub_download", fail)
    with pytest.raises(loader.DataLoadError, match="internet connection"):
        loader.download("some/dataset", tmp_path)


def test_D02_failed_save_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "restaurants.parquet"
    path.write_text("old")

    def fail(self, target, **kwargs):
        target.write_text("half")
        raise OSError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_parquet", fail)
    with pytest.raises(OSError, match="disk full"):
        build_dataset.save(pd.DataFrame(), path)
    assert [p.name for p in tmp_path.iterdir()] == ["restaurants.parquet"]
    assert path.read_text() == "old"
