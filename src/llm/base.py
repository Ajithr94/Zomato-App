"""The interface every LLM provider implements."""

from abc import ABC, abstractmethod

from src.models import LLMRanking


class LLMError(Exception):
    """The LLM gave no usable answer. Messages never contain keys or user text."""


class LLMClient(ABC):
    @abstractmethod
    def rank(self, system_prompt: str, user_prompt: str) -> LLMRanking:
        """Return the model's ranking, or raise LLMError."""
