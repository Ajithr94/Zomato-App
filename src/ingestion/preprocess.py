"""Turn raw Zomato rows into one clean row per restaurant."""

import hashlib
import re
from collections.abc import Iterable

import ftfy
import pandas as pd

from src.config import Settings
from src.models import BudgetTier, Restaurant

CITY = "Bangalore"  # the dataset covers no other city

TEXT_COLUMNS = ["name", "address", "location", "rest_type"]
LIST_COLUMNS = ["cuisines", "dish_liked", "listing_types"]
REQUIRED_COLUMNS = ["name", "location", "cuisines"]


def clean_text(value: object) -> str | None:
    """Repair garbled characters and tidy spaces. Blank becomes None."""
    if not isinstance(value, str):
        return None
    return " ".join(ftfy.fix_text(value).split()) or None


def parse_rating(value: object) -> float | None:
    """Parse "4.1/5" or "4.1 /5". "NEW", "-" and blank mean not rated."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"\s*(\d(?:\.\d+)?)\s*/\s*5\s*", value)
    if not match:
        return None
    rating = float(match.group(1))
    return rating if rating <= 5 else None


def parse_cost(value: object) -> int | None:
    """Parse "1,200". Zero, negative and non-numeric costs are unknown."""
    if not isinstance(value, str):
        return None
    digits = value.replace(",", "").strip()
    if not re.fullmatch(r"[0-9]+", digits):
        return None
    return int(digits) or None


def split_list(value: object) -> list[str]:
    """Split comma-separated text, dropping blanks and repeats."""
    if not isinstance(value, str):
        return []
    return unique(" ".join(part.split()) for part in value.split(","))


def unique(items: Iterable[str]) -> list[str]:
    """Remove blanks and repeats (ignoring case), keeping the original order."""
    seen: dict[str, str] = {}
    for item in items:
        if item:
            seen.setdefault(item.casefold(), item)
    return list(seen.values())


def area_group(location: str) -> str:
    """Map a sub-area to its wider area.

    "Koramangala 5th Block" -> "Koramangala"
    "ITPL Main Road, Whitefield" -> "Whitefield"
    """
    area = location.rsplit(",", 1)[-1].strip()
    return re.sub(r"\s+\d+(st|nd|rd|th) Block$", "", area)


def budget_tier(cost: int | None, settings: Settings) -> str | None:
    if pd.isna(cost):
        return None
    if cost <= settings.budget_low_max:
        return BudgetTier.LOW.value
    if cost <= settings.budget_medium_max:
        return BudgetTier.MEDIUM.value
    return BudgetTier.HIGH.value


def restaurant_key(name: str | None, address: str | None) -> str:
    """Identify a restaurant, ignoring capitals, punctuation and spacing."""
    return "|".join(
        " ".join(re.sub(r"\W+", " ", part or "").casefold().split()) for part in (name, address)
    )


def stable_id(key: str) -> int:
    """Derive a 63-bit ID from the key, so it survives rebuilds."""
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8]) >> 1


def parse_columns(raw: pd.DataFrame) -> pd.DataFrame:
    """Convert each raw column to its final type, still one row per listing."""
    yes_no = {"Yes": True, "No": False}
    rows = pd.DataFrame({column: map_unique(raw[column], clean_text) for column in TEXT_COLUMNS})
    rows["cuisines"] = raw["cuisines"].map(split_list)
    rows["dish_liked"] = raw["dish_liked"].map(split_list)
    rows["listing_types"] = raw["listed_in(type)"].map(split_list)
    rows["rating"] = raw["rate"].map(parse_rating).astype("Float64")
    rows["votes"] = raw["votes"].astype("int64")
    rows["cost_for_two"] = raw["approx_cost(for two people)"].map(parse_cost).astype("Int64")
    rows["online_order"] = raw["online_order"].map(yes_no).astype("boolean")
    rows["book_table"] = raw["book_table"].map(yes_no).astype("boolean")
    return rows


def map_unique(column: pd.Series, function) -> pd.Series:
    """Apply a slow function once per distinct value."""
    return column.map({value: function(value) for value in column.dropna().unique()})


def merge_duplicates(rows: pd.DataFrame) -> pd.DataFrame:
    """Combine all listings of a restaurant into one row.

    The best listing is the one with a rating and the most votes, so rating and
    votes always come from the same listing. Its blanks are filled from the
    others, and list columns are combined.
    """
    rows = rows.assign(
        key=[restaurant_key(*pair) for pair in zip(rows["name"], rows["address"])],
        rated=rows["rating"].notna(),
        **{f"{column}_text": rows[column].map(", ".join) for column in LIST_COLUMNS},
    )
    # Every other column breaks ties, so the result never depends on row order.
    tie_breakers = [
        *(column for column in rows if column not in {"key", "rated", "votes", *LIST_COLUMNS})
    ]
    rows = rows.sort_values(
        ["key", "rated", "votes", *tie_breakers],
        ascending=[True, False, False, *[True] * len(tie_breakers)],
    )
    groups = rows.groupby("key", sort=True)
    single_columns = [c for c in Restaurant.model_fields if c in rows and c not in LIST_COLUMNS]
    merged = groups[single_columns].first()  # first non-blank value per column
    for column in LIST_COLUMNS:
        merged[column] = groups[column].agg(lambda lists: unique(x for part in lists for x in part))
    return merged.reset_index()


def preprocess(raw: pd.DataFrame, settings: Settings) -> tuple[pd.DataFrame, dict[str, int]]:
    """Return the clean restaurants and how many were dropped for each reason."""
    merged = merge_duplicates(parse_columns(raw))

    dropped = {}
    for column in REQUIRED_COLUMNS:
        blank = merged[column].map(len) == 0 if column in LIST_COLUMNS else merged[column].isna()
        dropped[column] = int(blank.sum())
        merged = merged[~blank]

    merged = merged.assign(
        id=merged["key"].map(stable_id).astype("int64"),
        city=CITY,
        area_group=merged["location"].map(area_group),
        budget_tier=merged["cost_for_two"].map(lambda cost: budget_tier(cost, settings)),
    )
    if not merged["id"].is_unique:
        raise ValueError("Two restaurants have the same ID")
    return merged[list(Restaurant.model_fields)].reset_index(drop=True), dropped
