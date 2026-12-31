"""Connections: SQL (engine, session, get_db), MongoDB and Redis."""

from collections.abc import AsyncIterator
from functools import lru_cache
from uuid import uuid4

from pymongo import AsyncMongoClient, WriteConcern
from pymongo.asynchronous.collection import AsyncCollection
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    connect_args = {
        # Hosted poolers (Neon, PgBouncer) hand one server connection to many clients,
        # so prepared statements must not be reused by name.
        "statement_cache_size": 0,
        "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        "timeout": 10,
    }
    if settings.database_needs_tls:
        connect_args["ssl"] = True
    return create_async_engine(
        settings.async_database_url,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args=connect_args,
        # Keeps names and medicines out of the logs when a query fails.
        hide_parameters=True,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """One session per request. Routers and services commit; an error rolls back."""
    async with get_session_factory()() as session:
        yield session


@lru_cache
def get_mongo_client() -> AsyncMongoClient:
    settings = get_settings()
    return AsyncMongoClient(
        settings.mongo_url.get_secret_value(), serverSelectionTimeoutMS=5000, maxPoolSize=10
    )


def get_collection(name: str) -> AsyncCollection:
    """Majority writes: a saved reading survives the loss of one MongoDB node."""
    database = get_mongo_client()[get_settings().mongo_database]
    return database.get_collection(name, write_concern=WriteConcern("majority"))


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(
        get_settings().redis_url.get_secret_value(),
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=10,
    )


async def close_connections() -> None:
    await get_engine().dispose()
    await get_mongo_client().close()
    await get_redis().aclose()
    for cached in (get_engine, get_session_factory, get_mongo_client, get_redis):
        cached.cache_clear()
