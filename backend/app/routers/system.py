"""Health checks and the call an outside timer makes to start reminders."""

import asyncio
import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Header, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.db import get_engine, get_mongo_client, get_redis
from app.errors import NotAllowed
from app.schemas import Envelope
from app.services import queue
from app.services.reminders import REMINDER_JOB

CHECK_TIMEOUT_SECONDS = 5
logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])


async def check_postgres() -> None:
    async with get_engine().connect() as connection:
        await connection.execute(text("SELECT 1"))


async def check_mongo() -> None:
    await get_mongo_client().admin.command("ping")


async def check_redis() -> None:
    await get_redis().ping()


@router.get("/health/live")
async def is_alive() -> Envelope[str]:
    """Render calls this. It touches no database, so a slow one cannot restart the API."""
    return Envelope(data="ok")


@router.get("/health/ready")
async def is_ready() -> JSONResponse:
    results = {}
    for name, check in {
        "postgres": check_postgres,
        "mongodb": check_mongo,
        "redis": check_redis,
    }.items():
        try:
            await asyncio.wait_for(check(), CHECK_TIMEOUT_SECONDS)
            results[name] = "ok"
        except Exception as error:
            logger.warning("not ready", extra={"details": {name: type(error).__name__}})
            results[name] = "not reachable"
    is_healthy = all(result == "ok" for result in results.values())
    return JSONResponse({"data": results, "meta": {}}, status_code=200 if is_healthy else 503)


@router.post("/api/v1/internal/reminders", status_code=status.HTTP_202_ACCEPTED)
async def start_reminders(
    x_cron_secret: Annotated[str | None, Header()] = None,
) -> Envelope[str]:
    expected = get_settings().cron_secret.get_secret_value()
    if not secrets.compare_digest((x_cron_secret or "").encode(), expected.encode()):
        raise NotAllowed("Wrong or missing X-Cron-Secret header.")
    await queue.add_job(REMINDER_JOB)
    return Envelope(data="queued")
