"""Messages to people: always inside the app, and as a phone notification when allowed."""

import asyncio
import json
import logging
from uuid import UUID

import requests
from pywebpush import WebPushException, webpush
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session_factory
from app.models import Notification, PushSubscription
from app.services import queue

PUSH_JOB = "send_push"
GONE_STATUS_CODES = {404, 410}
logger = logging.getLogger(__name__)


async def notify(db: AsyncSession, user_id: UUID, title: str, body: str, link: str) -> None:
    """Adds the message to the caller's transaction and queues the phone notification."""
    db.add(Notification(user_id=user_id, title=title, body=body, link=link))
    if get_settings().vapid_private_key:
        payload = {"user_id": str(user_id), "title": title, "body": body, "link": link}
        await queue.add_job(PUSH_JOB, payload)


def send_to_browser(subscription: PushSubscription, message: str) -> bool:
    """Returns False when the browser has dropped this subscription."""
    settings = get_settings()
    try:
        webpush(
            {
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=message,
            vapid_private_key=settings.vapid_private_key.get_secret_value(),
            vapid_claims={"sub": settings.vapid_contact},
            timeout=10,
            ttl=3600,
        )
    except WebPushException as error:
        if error.response is not None and error.response.status_code in GONE_STATUS_CODES:
            return False
        logger.warning("push failed", extra={"details": {"problem": type(error).__name__}})
    except requests.RequestException as error:
        logger.warning("push failed", extra={"details": {"problem": type(error).__name__}})
    return True


async def send_push(payload: dict[str, str]) -> None:
    message = json.dumps({key: payload[key] for key in ("title", "body", "link")})
    async with get_session_factory()() as db:
        subscriptions = await db.scalars(
            select(PushSubscription).where(PushSubscription.user_id == UUID(payload["user_id"]))
        )
        for subscription in subscriptions.all():
            if not await asyncio.to_thread(send_to_browser, subscription, message):
                await db.execute(
                    delete(PushSubscription).where(PushSubscription.id == subscription.id)
                )
        await db.commit()
