from __future__ import annotations

import json
import os
import time
from typing import Any, Optional


class _MemoryCache:
    def __init__(self) -> None:
        self._values: dict[str, tuple[float, str]] = {}

    def get(self, key: str) -> Optional[str]:
        item = self._values.get(key)
        if not item:
            return None
        expires_at, value = item
        if expires_at < time.time():
            self._values.pop(key, None)
            return None
        return value

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        self._values[key] = (time.time() + max(int(ttl_seconds), 1), value)

    def incr(self, key: str) -> int:
        current = self.get(key)
        value = int(current or 0) + 1
        self.setex(key, 120, str(value))
        return value

    def expire(self, key: str, ttl_seconds: int) -> None:
        current = self.get(key)
        if current is not None:
            self.setex(key, ttl_seconds, current)


def _build_cache_client():
    redis_url = os.getenv("REDIS_URL")
    if redis_url:
        try:
            import redis  # type: ignore

            return redis.Redis.from_url(redis_url, socket_timeout=2, socket_connect_timeout=2)
        except Exception:
            pass
    return _MemoryCache()


cache_client = _build_cache_client()


def cache_get_json(key: str) -> Optional[Any]:
    try:
        value = cache_client.get(key)
        if value is None:
            return None
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        return json.loads(value)
    except Exception:
        return None


def cache_set_json(key: str, value: Any, ttl_seconds: int) -> None:
    try:
        cache_client.setex(key, ttl_seconds, json.dumps(value, default=str))
    except Exception:
        return None


def cache_incr_with_ttl(key: str, ttl_seconds: int) -> int:
    try:
        value = int(cache_client.incr(key))
        cache_client.expire(key, ttl_seconds)
        return value
    except Exception:
        return 1


def cache_backend_name() -> str:
    return "redis" if cache_client.__class__.__module__.startswith("redis") else "memory"
