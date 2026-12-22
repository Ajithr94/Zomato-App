"""A small in-memory cache of LLM rankings, safe to share between threads."""

import hashlib
import threading
import time
from collections import OrderedDict
from collections.abc import Callable

from src.models import LLMRanking


class RankingCache:
    def __init__(
        self,
        max_entries: int = 200,
        max_age_seconds: float = 3600,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._max_entries = max_entries
        self._max_age = max_age_seconds
        self._clock = clock
        self._entries: OrderedDict[str, tuple[float, LLMRanking]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def make_key(*parts: str) -> str:
        """Hash the parts, so the cache does not keep the user's text."""
        digest = hashlib.sha256()
        for part in parts:
            data = part.encode("utf-8", "surrogatepass")
            digest.update(f"{len(data)}:".encode() + data)
        return digest.hexdigest()

    def get(self, key: str) -> LLMRanking | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            stored_at, ranking = entry
            if self._clock() - stored_at >= self._max_age:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)  # least recently used goes first
            return ranking

    def put(self, key: str, ranking: LLMRanking) -> None:
        with self._lock:
            self._entries[key] = (self._clock(), ranking)
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
