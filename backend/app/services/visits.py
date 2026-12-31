"""Appointments and the reminders each one gets."""

from datetime import datetime, time, timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.errors import NotFound
from app.models import Role, User, Visit, utc_now
from app.schemas import VisitOut
from app.services import care, schedule
from app.services.notify import notify

MORNING, EVENING = time(8, 0), time(21, 0)
LOOK_AHEAD, LOOK_BACK = timedelta(days=4), timedelta(days=4)
PACK_THIS = "Pack your discharge paper, test reports and medicine strips."


class ReminderKind(StrEnum):
    THREE_DAYS_BEFORE = "three_days_before"
    EVENING_BEFORE = "evening_before"
    SAME_MORNING = "same_morning"
    DID_YOU_GO = "did_you_go"
    TELL_FAMILY = "tell_family"


# When each reminder is sent: days from the appointment, and the time of day in India.
REMINDER_PLAN = {
    ReminderKind.THREE_DAYS_BEFORE: (-3, MORNING),
    ReminderKind.EVENING_BEFORE: (-1, EVENING),
    ReminderKind.SAME_MORNING: (0, MORNING),
    ReminderKind.DID_YOU_GO: (1, MORNING),
    ReminderKind.TELL_FAMILY: (2, MORNING),
}
BEFORE_THE_VISIT = {
    ReminderKind.THREE_DAYS_BEFORE,
    ReminderKind.EVENING_BEFORE,
    ReminderKind.SAME_MORNING,
}


def local_time(value: datetime) -> datetime:
    return value.astimezone(get_settings().timezone)


def reminder_times(visit: Visit) -> dict[ReminderKind, datetime]:
    day = local_time(visit.starts_at).date()
    times = {
        kind: datetime.combine(day + timedelta(days=days), at, tzinfo=get_settings().timezone)
        for kind, (days, at) in REMINDER_PLAN.items()
    }
    return {
        kind: at
        for kind, at in times.items()
        if kind not in BEFORE_THE_VISIT or at < visit.starts_at
    }


def reminder_due_now(visit: Visit, now: datetime) -> ReminderKind | None:
    """The newest reminder not handled yet. Older ones are skipped, never sent late in a bunch."""
    due = [
        kind for kind, at in reminder_times(visit).items() if visit.reminders_checked_at < at <= now
    ]
    if not due:
        return None
    newest = due[-1]
    has_started = now >= visit.starts_at
    return None if newest in BEFORE_THE_VISIT and has_started else newest


def is_unconfirmed(visit: Visit, now: datetime) -> bool:
    """The day has passed and nobody has said whether the person went."""
    return not visit.is_done and local_time(visit.starts_at).date() < local_time(now).date()


def to_visit_out(visit: Visit, now: datetime) -> VisitOut:
    next_reminders = [
        at
        for kind, at in reminder_times(visit).items()
        if kind in BEFORE_THE_VISIT and at > max(now, visit.reminders_checked_at)
    ]
    return VisitOut(
        id=visit.id,
        title=visit.title,
        place=visit.place,
        starts_at=visit.starts_at,
        is_done=visit.is_done,
        is_unconfirmed=is_unconfirmed(visit, now),
        next_reminders=[] if visit.is_done else next_reminders,
    )


async def list_visits(db: AsyncSession, patient_id: UUID) -> list[VisitOut]:
    rows = await db.scalars(
        select(Visit).where(Visit.patient_id == patient_id).order_by(Visit.starts_at)
    )
    now = schedule.local_now()
    return [to_visit_out(visit, now) for visit in rows]


async def get_own_visit(db: AsyncSession, patient_id: UUID, visit_id: UUID) -> Visit:
    visit = await db.get(Visit, visit_id)
    if visit is None or visit.patient_id != patient_id:
        raise NotFound("We could not find that appointment.")
    return visit


def move_visit(visit: Visit, starts_at: datetime) -> None:
    """A new day starts a new set of reminders."""
    visit.starts_at = starts_at
    visit.is_done = False
    visit.reminders_checked_at = utc_now()


def day_and_time(visit: Visit) -> str:
    starts = local_time(visit.starts_at)
    clock = f"{starts:%I:%M %p}".lstrip("0").lower()
    return f"{starts:%A}, {starts.day} {starts:%B}, {clock}"


def day_and_place(visit: Visit) -> str:
    return ", ".join(part for part in (day_and_time(visit), visit.place) if part)


async def send_reminder(db: AsyncSession, visit: Visit, kind: ReminderKind) -> None:
    if kind is ReminderKind.TELL_FAMILY:
        await tell_family(db, visit)
        return
    when = day_and_place(visit)
    title, body = {
        ReminderKind.THREE_DAYS_BEFORE: (f"{visit.title} in 3 days", when),
        ReminderKind.EVENING_BEFORE: (f"{visit.title} tomorrow", f"{when}. {PACK_THIS}"),
        ReminderKind.SAME_MORNING: (f"{visit.title} today", when),
        ReminderKind.DID_YOU_GO: (
            f"Did you go? {visit.title}",
            "Tell us yes, or pick a new day if you missed it.",
        ),
    }[kind]
    await notify(db, visit.patient_id, title, body, "/visits")


async def tell_family(db: AsyncSession, visit: Visit) -> None:
    patient = await db.get_one(User, visit.patient_id)
    for carer_id in await care.list_linked(db, visit.patient_id, Role.FAMILY):
        await notify(
            db,
            carer_id,
            "Appointment not confirmed",
            f"{patient.full_name}: {visit.title}, {day_and_time(visit)}. "
            "They may have gone, so ask. If it was missed, help them pick a new day.",
            f"/care/{visit.patient_id}",
        )


async def remind_about_visits(db: AsyncSession, now: datetime) -> None:
    visits = await db.scalars(
        select(Visit)
        .where(
            Visit.is_done.is_(False),
            Visit.starts_at.between(now - LOOK_BACK, now + LOOK_AHEAD),
        )
        .with_for_update()
    )
    for visit in visits.all():
        kind = reminder_due_now(visit, now)
        if kind:
            await send_reminder(db, visit, kind)
        visit.reminders_checked_at = now
