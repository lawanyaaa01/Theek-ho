"""Tests use real PostgreSQL, MongoDB and Redis. Only Gemini is replaced."""

import os
from collections.abc import AsyncIterator, Awaitable, Callable
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text, update

os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": os.getenv(
            "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/theekho_test"
        ),
        "MONGO_URL": os.getenv("TEST_MONGO_URL", "mongodb://localhost:27017"),
        "MONGO_DATABASE": "theekho_test",
        "REDIS_URL": os.getenv("TEST_REDIS_URL", "redis://localhost:6379/9"),
        "JWT_SECRET": "test-secret-test-secret-test-secret",
        "CRON_SECRET": "test-cron-secret-test-cron-secret-1",
        "RUN_WORKER_IN_API": "false",
        "LOG_LEVEL": "ERROR",
    }
)

from app.config import Settings  # noqa: E402

Settings.model_config["env_file"] = None  # Never use the real keys in a local .env.

from app.db import Base, close_connections, get_engine, get_mongo_client, get_redis  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services import gemini  # noqa: E402

APP_HEADER = {"X-Requested-With": "theekho"}


class Person:
    """A signed-in user with their own cookies."""

    def __init__(self, client: AsyncClient, session: dict) -> None:
        self.client = client
        self.id = session["user"]["id"]
        client.headers["Authorization"] = f"Bearer {session['access_token']}"

    async def call(self, method: str, path: str, expect: int = 200, **options):
        response = await self.client.request(method, f"/api/v1{path}", **options)
        assert response.status_code == expect, response.text
        return response.json().get("data") if response.content else None


SignUp = Callable[..., Awaitable[Person]]


@pytest.fixture(scope="session", autouse=True)
async def fresh_databases() -> AsyncIterator[None]:
    async with get_engine().begin() as connection:
        for command in (
            "DROP SCHEMA public CASCADE",
            "CREATE SCHEMA public",
            "CREATE EXTENSION cube",
            "CREATE EXTENSION earthdistance",
        ):
            await connection.execute(text(command))
        await connection.run_sync(Base.metadata.create_all)
    await get_mongo_client().drop_database("theekho_test")
    yield
    await close_connections()


@pytest.fixture(autouse=True)
async def empty_redis() -> None:
    await get_redis().flushdb()


@pytest.fixture
async def new_client() -> AsyncIterator[Callable[[], AsyncClient]]:
    clients = []

    def create() -> AsyncClient:
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        client = AsyncClient(transport=transport, base_url="http://test", headers=APP_HEADER)
        clients.append(client)
        return client

    yield create
    for client in clients:
        await client.aclose()


@pytest.fixture
def sign_up(new_client) -> SignUp:
    async def create(
        role: str = "patient", name: str = "Test Person", approved: bool = True, **extra: str
    ) -> Person:
        client = new_client()
        body = {
            "email": f"{uuid4().hex}@example.com",
            "password": "a-long-password",
            "full_name": name,
            "role": role,
            "workplace": "City Hospital",
            "licence_number": "MH-1234",
        } | extra
        response = await client.post("/api/v1/auth/register", json=body)
        assert response.status_code == 201, response.text
        person = Person(client, response.json()["data"])
        if approved:
            async with get_engine().begin() as connection:
                await connection.execute(
                    update(User).where(User.id == person.id).values(is_approved=True)
                )
        return person

    return create


@pytest.fixture
def fake_gemini(monkeypatch):
    """Answers with the queued replies and remembers what it was asked."""
    replies: list = []
    prompts: list[str] = []

    async def generate_content(*, model, contents, config):
        prompts.append(contents[0].text)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(text=reply)

    models = SimpleNamespace(generate_content=generate_content)
    client = SimpleNamespace(aio=SimpleNamespace(models=models))
    monkeypatch.setattr(gemini, "get_client", lambda: client)
    monkeypatch.setattr(gemini, "backoff_seconds", lambda attempt: 0)
    return SimpleNamespace(replies=replies, prompts=prompts)
