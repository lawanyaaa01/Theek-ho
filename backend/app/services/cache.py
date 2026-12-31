"""Redis cache and rate limits. If Redis is down the app keeps working without them."""

import logging

from pydantic import BaseModel, ValidationError
from redis.exceptions import RedisError

from app.db import get_redis
from app.errors import TooManyRequests

logger = logging.getLogger(__name__)


async def read_cache[T: BaseModel](key: str, model: type[T]) -> T | None:
    try:
        stored = await get_redis().get(key)
        return model.model_validate_json(stored) if stored else None
    except (RedisError, ValidationError):
        logger.warning("cache read failed", extra={"details": {"key": key}})
        return None


async def write_cache(key: str, value: BaseModel, seconds: int) -> None:
    try:
        await get_redis().set(key, value.model_dump_json(), ex=seconds)
    except RedisError:
        logger.warning("cache write failed", extra={"details": {"key": key}})


async def check_rate_limit(name: str, who: str, limit: int, seconds: int) -> None:
    """Fixed window counter shared by every API instance."""
    key = f"rate:{name}:{who}"
    try:
        async with get_redis().pipeline(transaction=True) as pipeline:
            pipeline.incr(key)
            pipeline.expire(key, seconds, nx=True)
            count, _ = await pipeline.execute()
    except RedisError:
        logger.warning("rate limit skipped", extra={"details": {"limit": name}})
        return
    if count > limit:
        raise TooManyRequests("That was a lot of requests. Wait a little and try again.")
