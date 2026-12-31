"""Runs queued jobs. Start it alone with `python -m app.worker`, or inside the API."""

import asyncio
import logging

from redis.exceptions import RedisError

from app.config import get_settings
from app.db import close_connections
from app.logs import configure_logging
from app.services.notify import PUSH_JOB, send_push
from app.services.papers import READING_JOB, read_paper
from app.services.queue import return_unfinished_jobs, run_next_job
from app.services.reminders import REMINDER_JOB, send_reminders
from app.services.stock import IMPORT_JOB, import_stock

HANDLERS = {
    READING_JOB: read_paper,
    PUSH_JOB: send_push,
    REMINDER_JOB: send_reminders,
    IMPORT_JOB: import_stock,
}
PAUSE_AFTER_REDIS_ERROR = 5
logger = logging.getLogger(__name__)


async def work_forever() -> None:
    is_first_run = True
    while True:
        try:
            if is_first_run:
                await return_unfinished_jobs()
                is_first_run = False
            await run_next_job(HANDLERS)
        except (RedisError, OSError):
            logger.warning("redis is not reachable, waiting")
            await asyncio.sleep(PAUSE_AFTER_REDIS_ERROR)


async def main() -> None:
    configure_logging(get_settings().log_level)
    try:
        await work_forever()
    finally:
        await close_connections()


if __name__ == "__main__":
    asyncio.run(main())
