"""Async Redis pool helper."""

import structlog
from redis.asyncio import Redis, from_url

from app.config import get_settings

logger = structlog.get_logger(__name__)

_pool: Redis | None = None


def get_redis() -> Redis:
    """Return the shared async Redis connection pool (creates on first call)."""
    global _pool  # noqa: PLW0603
    if _pool is None:
        settings = get_settings()
        _pool = from_url(settings.REDIS_URL, decode_responses=True)
        logger.info("redis.pool.initialized")
    return _pool


class RedisClient:
    """Thin async wrapper providing the operations used by the application."""

    def __init__(self) -> None:
        """Obtain the shared Redis pool."""
        self._redis = get_redis()

    async def get(self, key: str) -> str | None:
        """Get a string value by key."""
        return await self._redis.get(key)

    async def set(self, key: str, value: str, ttl: int | None = None) -> None:
        """Set a string value; optional TTL in seconds."""
        if ttl:
            await self._redis.setex(key, ttl, value)
        else:
            await self._redis.set(key, value)

    async def delete(self, key: str) -> None:
        """Delete a key."""
        await self._redis.delete(key)

    async def lpush(self, queue: str, *values: str) -> int:
        """Prepend values to a list (queue head)."""
        return await self._redis.lpush(queue, *values)

    async def lrange(self, queue: str, start: int, end: int) -> list[str]:
        """Return a range of elements from a list."""
        return await self._redis.lrange(queue, start, end)

    async def llen(self, queue: str) -> int:
        """Return the length of a list."""
        return await self._redis.llen(queue)
