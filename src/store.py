"""Read access to the processed restaurant data."""

from collections.abc import Iterable
from difflib import get_close_matches
from pathlib import Path

import pandas as pd

from src.config import PROCESSED_DATA_PATH
from src.ingestion.preprocess import CITY, LIST_COLUMNS
from src.models import Restaurant

CITY_ALIASES = {"bangalore", "bengaluru"}


class StoreError(Exception):
    """The processed data file is missing or unreadable."""


class UnknownValueError(ValueError):
    """The user asked for a location or cuisine that is not in the data."""

    def __init__(self, message: str, suggestions: list[str]):
        if suggestions:
            message += f" Did you mean: {', '.join(suggestions)}?"
        super().__init__(message)
        self.suggestions = suggestions


class RestaurantStore:
    def __init__(self, restaurants: pd.DataFrame):
        self.restaurants = restaurants
        self._row_by_id = {id_: row for row, id_ in enumerate(restaurants["id"])}
        self._area_groups = set(restaurants["area_group"])
        self._locations = sorted({*restaurants["location"], *self._area_groups})
        self._cuisines = sorted(restaurants["cuisines"].explode().dropna().unique())

    @classmethod
    def load(cls, path: Path = PROCESSED_DATA_PATH) -> "RestaurantStore":
        hint = "Run scripts/build_dataset.py to build it."
        try:
            restaurants = pd.read_parquet(path)
        except FileNotFoundError as error:
            raise StoreError(f"Restaurant data not found at {path}. {hint}") from error
        except (OSError, ValueError) as error:
            raise StoreError(f"Restaurant data at {path} is damaged. {hint}") from error
        missing = [column for column in Restaurant.model_fields if column not in restaurants]
        if missing:
            raise StoreError(f"Restaurant data is missing {', '.join(missing)}. {hint}")
        for column in LIST_COLUMNS:  # Parquet returns arrays
            restaurants[column] = restaurants[column].map(list)
        return cls(restaurants)

    def get_locations(self) -> list[str]:
        """All areas, with the whole city first."""
        return [CITY, *self._locations]

    def get_cuisines(self) -> list[str]:
        return list(self._cuisines)

    def get_by_ids(self, ids: Iterable[int]) -> list[Restaurant]:
        """Return restaurants in the order given. Unknown IDs raise KeyError."""
        rows = self.restaurants.iloc[[self._row_by_id[id_] for id_ in ids]]
        return [
            Restaurant(
                **{
                    key: value if isinstance(value, list) or pd.notna(value) else None
                    for key, value in record.items()
                }
            )
            for record in rows.to_dict("records")
        ]

    def resolve_location(self, text: str) -> str:
        """Match a location, ignoring capitals and spacing. Never guesses."""
        if normalize(text) in CITY_ALIASES:
            return CITY
        return resolve(
            text,
            self._locations,
            f'"{text}" is not an area in our data, which covers only {CITY}.',
        )

    def resolve_cuisines(self, cuisines: Iterable[str]) -> list[str]:
        """Match cuisines, ignoring capitals, spacing and repeats."""
        matched = (
            resolve(text, self._cuisines, f'"{text}" is not a cuisine in our data.')
            for text in cuisines
        )
        return list(dict.fromkeys(matched))

    def in_location(self, location: str) -> pd.DataFrame:
        """Restaurants in a resolved location. An area group includes its sub-areas."""
        if location == CITY:
            return self.restaurants
        column = "area_group" if location in self._area_groups else "location"
        return self.restaurants[self.restaurants[column] == location]


def normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def resolve(text: str, options: list[str], message: str) -> str:
    """Return the matching option, or raise with suggestions."""
    by_normalized = {normalize(option): option for option in options}
    wanted = normalize(text)
    if wanted in by_normalized:
        return by_normalized[wanted]
    # "HSR Layout" should suggest "HSR" before the similarly spelled "HBR Layout".
    containing = [
        key for key in by_normalized if wanted and (f" {key} " in f" {wanted} " or wanted in key)
    ]
    similar = get_close_matches(wanted, by_normalized, n=3, cutoff=0.75)
    suggestions = list(dict.fromkeys([*containing, *similar]))[:3]
    raise UnknownValueError(message, [by_normalized[key] for key in suggestions])
