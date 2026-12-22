"""Groq implementation of the LLM interface."""

import logging
import queue
import threading
import time
from collections.abc import Callable
from typing import Any

from groq import APIStatusError, Groq, GroqError
from groq.types.chat import ChatCompletion
from pydantic import ValidationError

from src.config import API_KEY_VAR, Settings
from src.llm.base import LLMClient, LLMError
from src.models import LLMRanking

logger = logging.getLogger(__name__)


class GroqClient(LLMClient):
    """Can be created without an API key. `rank` then raises LLMError."""

    def __init__(self, settings: Settings, client: Groq | None = None):
        self._settings = settings
        self._client = client
        if client is None:
            try:
                self._client = Groq(
                    timeout=settings.llm_timeout_seconds, max_retries=settings.llm_max_retries
                )
            except GroqError:  # raised when there is no key
                pass

    def rank(self, system_prompt: str, user_prompt: str) -> LLMRanking:
        if self._client is None:
            raise LLMError(f"No Groq API key found. Set {API_KEY_VAR} in .env.")
        settings = self._settings
        started = time.perf_counter()
        try:
            response = run_with_deadline(
                lambda: self._request(system_prompt, user_prompt),
                settings.llm_total_timeout_seconds,
            )
        except Exception as error:  # any failure in the SDK must lead to the fallback
            raise LLMError(
                f"Groq request failed for {settings.llm_model}: {describe(error)}"
            ) from error

        if not isinstance(response, ChatCompletion):  # such as a proxy's HTML page
            raise LLMError("Groq's reply was not a chat completion.")
        if response.usage:
            logger.info(
                "Groq used %d prompt and %d completion tokens in %.1fs",
                response.usage.prompt_tokens,
                response.usage.completion_tokens,
                time.perf_counter() - started,
            )
        if not response.choices:
            raise LLMError("Groq returned no answer.")
        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise LLMError(f"Groq's answer was cut off at {settings.llm_max_tokens} tokens.")
        if not choice.message.content:
            raise LLMError(f"Groq's answer was empty (finish reason: {choice.finish_reason}).")
        try:
            return LLMRanking.model_validate_json(choice.message.content)
        except ValidationError:
            # The original error quotes the answer, which may repeat the user's text.
            raise LLMError("Groq's answer did not match the expected format.") from None

    def _request(self, system_prompt: str, user_prompt: str) -> ChatCompletion:
        settings = self._settings
        return self._client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=settings.llm_temperature,
            reasoning_effort=settings.llm_effort,
            include_reasoning=False,
            max_completion_tokens=settings.llm_max_tokens,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "restaurant_ranking",
                    "strict": True,
                    "schema": LLMRanking.model_json_schema(),
                },
            },
        )


def run_with_deadline(action: Callable[[], Any], seconds: float) -> Any:
    """Run the action, but stop waiting for it after `seconds`.

    The SDK limits each attempt, not the total of attempts and the pauses between
    them. A late action is left to finish on a daemon thread, which does not stop
    the program from closing. Raises TimeoutError at the deadline.
    """
    outcome: queue.SimpleQueue = queue.SimpleQueue()

    def work() -> None:
        try:
            outcome.put((action(), None))
        except Exception as error:
            outcome.put((None, error))

    threading.Thread(target=work, daemon=True).start()
    try:
        value, error = outcome.get(timeout=seconds)
    except queue.Empty:
        raise TimeoutError from None
    if error:
        raise error
    return value


def describe(error: Exception) -> str:
    """Name the error without its message, which can include account details."""
    text = type(error).__name__
    if isinstance(error, APIStatusError):
        text += f", status {error.status_code}"
        body = error.body if isinstance(error.body, dict) else {}
        detail = body.get("error", body)
        if isinstance(detail, dict) and detail.get("code"):
            text += f", {detail['code']}"
    return text
