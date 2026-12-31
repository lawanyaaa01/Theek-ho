"""A small Redis job queue.

A job moves from `waiting` to `working` in one step, so a crash never loses it.
Failed jobs run again up to MAX_ATTEMPTS times and then go to `failed` for a person to read.
"""

import json
import logging
from collections.abc import Awaitable, Callable
from uuid import uuid4

from redis.exceptions import RedisError

from app.db import get_redis
from app.errors import ServiceUnavailable

WAITING = "jobs:waiting"
WORKING = "jobs:working"
FAILED = "jobs:failed"
MAX_ATTEMPTS = 3
WAIT_SECONDS = 5

logger = logging.getLogger(__name__)
JobHandler = Callable[[dict[str, str]], Awaitable[None]]


async def add_job(name: str, payload: dict[str, str] | None = None) -> None:
    job = {"id": uuid4().hex, "name": name, "payload": payload or {}, "attempts": 0}
    try:
        await get_redis().lpush(WAITING, json.dumps(job))
    except RedisError as error:
        raise ServiceUnavailable("We could not start that just now. Try again soon.") from error


async def return_unfinished_jobs() -> None:
    """Called when a worker starts: jobs left behind by a crash go back in line."""
    redis = get_redis()
    while await redis.lmove(WORKING, WAITING, "RIGHT", "RIGHT"):
        logger.info("returned an unfinished job")


async def run_next_job(handlers: dict[str, JobHandler], wait_seconds: int = WAIT_SECONDS) -> bool:
    """Run one job. Returns False when there was nothing to do."""
    redis = get_redis()
    raw_job = await redis.blmove(WAITING, WORKING, wait_seconds, "RIGHT", "LEFT")
    if raw_job is None:
        return False

    job = json.loads(raw_job)
    details = {"job": job["name"], "job_id": job["id"], "attempt": job["attempts"] + 1}
    try:
        await handlers[job["name"]](job["payload"])
        logger.info("job done", extra={"details": details})
    except Exception:
        logger.exception("job failed", extra={"details": details})
        job["attempts"] += 1
        target = WAITING if job["attempts"] < MAX_ATTEMPTS else FAILED
        await redis.lpush(target, json.dumps(job))
    finally:
        await redis.lrem(WORKING, 1, raw_job)
    return True
