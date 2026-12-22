"""Phase 0 tests. IDs refer to `edge cases.md`."""

import importlib
import os

import pytest
from pydantic import ValidationError

from src import config


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Isolate os.environ: load_dotenv and clean_api_key both change it."""
    names = {config.API_KEY_VAR, *config.ENV_OVERRIDES}
    env = {k: v for k, v in os.environ.items() if k not in names}
    monkeypatch.setattr(os, "environ", env)


@pytest.fixture
def env_file(tmp_path):
    def write(text: str):
        path = tmp_path / ".env"
        path.write_text(text, encoding="utf-8")
        return path

    return write


@pytest.mark.parametrize(
    "name",
    ["huggingface_hub", "pandas", "pyarrow", "pydantic", "groq", "streamlit", "dotenv", "ftfy"],
)
def test_packages_import(name):
    importlib.import_module(name)


def test_S02_missing_env_file_uses_defaults(tmp_path):
    settings = config.load_settings(tmp_path / "missing.env")
    assert settings == config.Settings()
    assert config.API_KEY_VAR not in os.environ


@pytest.mark.parametrize("line", ["", "   ", config.API_KEY_PLACEHOLDER])
def test_S04_blank_or_placeholder_key_is_missing(env_file, line):
    config.load_settings(env_file(f"{config.API_KEY_VAR}={line}\n"))
    assert config.API_KEY_VAR not in os.environ


def test_S04_key_is_trimmed():
    os.environ[config.API_KEY_VAR] = ' "fake-key" '
    config.clean_api_key()
    assert os.environ[config.API_KEY_VAR] == "fake-key"


def test_S07_paths_do_not_depend_on_current_folder():
    assert config.PROCESSED_DATA_PATH.is_absolute()
    assert (config.PROJECT_ROOT / "requirements.txt").is_file()


def test_S08_budget_limits_must_be_in_order():
    with pytest.raises(ValidationError, match="budget_low_max"):
        config.Settings(budget_low_max=600, budget_medium_max=300)


def test_llm_defaults_are_for_groq():
    settings = config.Settings()
    assert config.API_KEY_VAR == "GROQ_API_KEY"
    assert settings.llm_model == "openai/gpt-oss-120b"
    assert (settings.llm_effort, settings.llm_temperature) == ("low", 0.2)
    assert settings.llm_max_tokens == 4000


def test_S08_bad_override_names_the_setting(env_file):
    with pytest.raises(ValidationError, match="llm_effort"):
        config.load_settings(env_file("LLM_EFFORT=extreme\n"))


def test_env_overrides_are_applied(env_file):
    settings = config.load_settings(env_file("LLM_MODEL=other-model\nLLM_TIMEOUT_SECONDS=5\n"))
    assert settings.llm_model == "other-model"
    assert settings.llm_timeout_seconds == 5
