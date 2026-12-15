"""
Redis-backed IAutoPlanDraftStore: one key per user with a time to live, so
a draft nobody confirms or discards goes away on its own. Losing the keys,
by a restart or a flush, only loses open drafts, which a planner runs again.
Redis errors propagate, since a draft that cannot be kept cannot be
reviewed either.
"""

from typing import cast

import redis.asyncio

_KEY = "glados:autoplan:draft:{user_id}"


class RedisAutoPlanDraftStore:
    def __init__(self, client: redis.asyncio.Redis) -> None:
        self._redis = client

    async def save(self, user_id: int, payload: str, ttl_seconds: int) -> None:
        await self._redis.set(_KEY.format(user_id=user_id), payload, ex=ttl_seconds)

    async def load(self, user_id: int) -> str | None:
        return cast("str | None", await self._redis.get(_KEY.format(user_id=user_id)))

    async def delete(self, user_id: int) -> None:
        await self._redis.delete(_KEY.format(user_id=user_id))
