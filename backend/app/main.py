"""Creates the FastAPI app and includes the routers. No business logic lives here."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import close_connections
from app.errors import register_error_handlers
from app.logs import RequestLogMiddleware, configure_logging
from app.routers import (
    admin,
    auth,
    care,
    doses,
    emergency,
    food,
    medicines,
    notifications,
    papers,
    patients,
    pharmacies,
    pharmacy_desk,
    questions,
    safety,
    system,
    visits,
)
from app.worker import work_forever


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    worker = asyncio.create_task(work_forever()) if get_settings().run_worker_in_api else None
    yield
    if worker:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker
    await close_connections()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="TheekHo API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    )
    app.add_middleware(RequestLogMiddleware)

    api = APIRouter(prefix="/api/v1")
    for module in (
        auth, admin, care, patients, papers, medicines, doses, food, safety, visits, questions,
        pharmacies, pharmacy_desk, emergency, notifications,
    ):  # fmt: skip
        api.include_router(module.router)
    app.include_router(api)
    app.include_router(system.router)
    return app


app = create_app()
