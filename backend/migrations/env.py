"""Runs migrations with the same settings and connection as the app."""

import asyncio

from alembic import context
from sqlalchemy import Connection

from app import models
from app.db import get_engine

target_metadata = models.Base.metadata


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = get_engine()
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(run_online())
