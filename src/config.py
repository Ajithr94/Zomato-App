"""Project settings. Defaults live here; a few can be overridden in .env."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, model_validator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "restaurants.parquet"

API_KEY_VAR = "GROQ_API_KEY"
API_KEY_PLACEHOLDER = "your-api-key-here"

# Environment variable -> Settings field
ENV_OVERRIDES = {
    "LLM_MODEL": "llm_model",
    "LLM_EFFORT": "llm_effort",
    "LLM_TIMEOUT_SECONDS": "llm_timeout_seconds",
}


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_name: str = "ManikaSaini/zomato-restaurant-recommendation"

    # Cost for two, in rupees. Upper limits are inclusive; above medium is "high".
    budget_low_max: int = Field(default=300, gt=0)
    budget_medium_max: int = Field(default=600, gt=0)

    max_candidates: int = Field(default=25, ge=1)

    llm_model: str = Field(default="openai/gpt-oss-120b", min_length=1)
    llm_effort: Literal["low", "medium", "high"] = "low"
    llm_timeout_seconds: float = Field(default=30, gt=0)  # each attempt
    llm_total_timeout_seconds: float = Field(default=45, gt=0)  # all attempts and pauses
    llm_max_retries: int = Field(default=2, ge=0)
    llm_max_tokens: int = Field(default=4000, gt=0)  # includes reasoning tokens
    llm_temperature: float = Field(default=0.2, ge=0, le=2)

    @model_validator(mode="after")
    def check_budget_order(self) -> "Settings":
        if self.budget_low_max >= self.budget_medium_max:
            raise ValueError("budget_low_max must be less than budget_medium_max")
        return self


def clean_api_key() -> None:
    """Tidy the key in the environment, where the Groq SDK reads it.

    An empty or placeholder key is removed, so it is reported as missing instead
    of being sent to Groq and rejected.
    """
    key = os.environ.get(API_KEY_VAR)
    if key is None:
        return
    key = key.strip().strip("\"'").strip()
    if key and key != API_KEY_PLACEHOLDER:
        os.environ[API_KEY_VAR] = key
    else:
        del os.environ[API_KEY_VAR]


def load_settings(env_file: Path = PROJECT_ROOT / ".env") -> Settings:
    """Read .env (existing environment variables win) and validate settings."""
    load_dotenv(env_file)
    clean_api_key()
    overrides = {
        field: os.environ[var].strip()
        for var, field in ENV_OVERRIDES.items()
        if os.environ.get(var, "").strip()
    }
    return Settings(**overrides)
