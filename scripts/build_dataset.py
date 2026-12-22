"""Build data/processed/restaurants.parquet from the Hugging Face dataset.

Run with: .venv\\Scripts\\python.exe scripts\\build_dataset.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from src.config import PROCESSED_DATA_PATH, RAW_DATA_DIR, load_settings  # noqa: E402
from src.ingestion.loader import DataLoadError, download, read_raw  # noqa: E402
from src.ingestion.preprocess import preprocess  # noqa: E402

EXPECTED_RAW_ROWS = 51_717


def save(restaurants: pd.DataFrame, path: Path) -> None:
    """Write to a temporary file first, so a failure keeps the old file intact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    try:
        restaurants.to_parquet(temporary, index=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def print_summary(raw_rows: int, restaurants: pd.DataFrame, dropped: dict[str, int]) -> None:
    total = len(restaurants)
    print(f"Raw rows:     {raw_rows:,}")
    print(f"Restaurants:  {total:,}")
    print(f"Dropped:      {', '.join(f'{n} without {column}' for column, n in dropped.items())}")
    print(
        f"Areas:        {restaurants['location'].nunique()}"
        f" ({restaurants['area_group'].nunique()} after grouping)"
    )
    print(f"Cuisines:     {restaurants['cuisines'].explode().nunique()}")
    print("Missing values:")
    for column in ("rating", "cost_for_two", "rest_type"):
        missing = restaurants[column].isna().sum()
        print(f"  {column:<13}{missing:>6,}  {missing / total:.1%}")
    no_dishes = (restaurants["dish_liked"].map(len) == 0).sum()
    print(f"  {'dish_liked':<13}{no_dishes:>6,}  {no_dishes / total:.1%}")
    print("Budget tiers:")
    for tier, count in restaurants["budget_tier"].value_counts().items():
        print(f"  {tier:<13}{count:>6,}  {count / total:.1%}")


def main() -> int:
    settings = load_settings()
    try:
        print("Loading raw data (the first run downloads about 150 MB)...")
        raw = read_raw(download(settings.dataset_name, RAW_DATA_DIR))
        if abs(len(raw) - EXPECTED_RAW_ROWS) > 0.05 * EXPECTED_RAW_ROWS:
            print(f"Warning: expected about {EXPECTED_RAW_ROWS:,} raw rows, got {len(raw):,}")
        restaurants, dropped = preprocess(raw, settings)
        save(restaurants, PROCESSED_DATA_PATH)
    except DataLoadError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(
            f"Error: could not write {PROCESSED_DATA_PATH}. Close any program using it and "
            f"check disk space. The previous file was kept. Cause: {error}",
            file=sys.stderr,
        )
        return 1
    print_summary(len(raw), restaurants, dropped)
    print(f"Saved to {PROCESSED_DATA_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
