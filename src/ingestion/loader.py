"""Download the raw Zomato dataset from Hugging Face and read it."""

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

# Hugging Face's Parquet copy of the dataset (the original is a 574 MB CSV),
# pinned to one commit so that every build reads the same data.
REVISION = "3d220f992c7b5a73ae21520ec9c87eacc4f7b23c"
FILES = ("default/train/0000.parquet", "default/train/0001.parquet")

COLUMNS = [
    "name",
    "address",
    "location",
    "cuisines",
    "rate",
    "votes",
    "approx_cost(for two people)",
    "rest_type",
    "dish_liked",
    "listed_in(type)",
    "online_order",
    "book_table",
]


class DataLoadError(Exception):
    """The raw dataset could not be downloaded or read."""


def download(dataset_name: str, raw_dir: Path) -> list[Path]:
    """Return local paths to the raw files, downloading only what is missing."""
    try:
        return [
            Path(
                hf_hub_download(
                    dataset_name,
                    filename,
                    repo_type="dataset",
                    revision=REVISION,
                    local_dir=raw_dir,
                )
            )
            for filename in FILES
        ]
    except Exception as error:  # the hub raises many unrelated types
        raise DataLoadError(
            f"Could not download {dataset_name}. Check your internet connection "
            f"and try again. Cause: {type(error).__name__}: {error}"
        ) from error


def read_raw(paths: list[Path]) -> pd.DataFrame:
    """Read the needed columns, failing clearly if the schema has changed."""
    frames = []
    for path in paths:
        try:
            available = pq.read_schema(path).names
            missing = [column for column in COLUMNS if column not in available]
            if missing:
                raise DataLoadError(f"{path.name} is missing columns: {', '.join(missing)}")
            frames.append(pd.read_parquet(path, columns=COLUMNS))
        except (OSError, ValueError) as error:
            raise DataLoadError(
                f"{path} is damaged or unreadable. Delete it and build again. Cause: {error}"
            ) from error
    return pd.concat(frames, ignore_index=True)
