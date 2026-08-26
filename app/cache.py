import hashlib
from threading import Lock

from cachetools import TTLCache

from app.config import settings


class QueryCache:
    """Thread-safe TTL cache for query results. Invalidated on every document change."""

    def __init__(self) -> None:
        self._cache: TTLCache = TTLCache(
            maxsize=settings.query_cache_max_size,
            ttl=settings.query_cache_ttl,
        )
        self._lock = Lock()

    def _key(self, query: str) -> str:
        return hashlib.sha256(query.lower().strip().encode()).hexdigest()

    def get(self, query: str) -> dict | None:
        with self._lock:
            return self._cache.get(self._key(query))

    def set(self, query: str, answer: str, citations: list) -> None:
        with self._lock:
            self._cache[self._key(query)] = {"answer": answer, "citations": citations}

    def clear_all(self) -> None:
        with self._lock:
            self._cache.clear()

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._cache)


query_cache = QueryCache()
