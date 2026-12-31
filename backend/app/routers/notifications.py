"""Messages inside the app, and turning phone notifications on."""

from fastapi import APIRouter, status
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from app.config import get_settings
from app.dependencies import CurrentUser, DbSession
from app.models import Notification, PushSubscription, utc_now
from app.schemas import Envelope, NotificationOut, PushSubscriptionIn

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(user: CurrentUser, db: DbSession) -> Envelope[list[NotificationOut]]:
    rows = await db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(30)
    )
    data = [NotificationOut.model_validate(row) for row in rows]
    return Envelope(data=data, meta={"unread": sum(item.read_at is None for item in data)})


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(user: CurrentUser, db: DbSession) -> None:
    await db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=utc_now())
    )
    await db.commit()


@router.get("/push-key")
async def get_push_key(_: CurrentUser) -> Envelope[str | None]:
    """The public half of the key. Null means phone notifications are not set up."""
    return Envelope(data=get_settings().vapid_public_key)


@router.post("/push-subscriptions", status_code=status.HTTP_204_NO_CONTENT)
async def save_push_subscription(
    request: PushSubscriptionIn, user: CurrentUser, db: DbSession
) -> None:
    """One browser belongs to whoever signed in last, so a shared phone never leaks messages."""
    values = {
        "user_id": user.id,
        "p256dh": request.keys.p256dh,
        "auth": request.keys.auth,
    }
    await db.execute(
        insert(PushSubscription)
        .values(endpoint=request.endpoint, **values)
        .on_conflict_do_update(index_elements=["endpoint"], set_=values)
    )
    await db.commit()
