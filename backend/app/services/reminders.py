"""The round the timer starts: doses, appointments, home checks, refills, clearing old demos."""

from collections import defaultdict
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_redis, get_session_factory
from app.models import DoseLog, DoseStatus, Medicine, PatientProfile, Role, User, utc_now
from app.services import care, schedule
from app.services.demo import delete_old_demos
from app.services.home_checks import remind_about_checks
from app.services.notify import notify
from app.services.pharmacies import remind_about_refills
from app.services.visits import remind_about_visits

REMINDER_JOB = "send_reminders"
REPEAT_AFTER = timedelta(minutes=14)  # The timer runs every 15 and can be a second early.
MAX_REMINDERS = 2
LOCK_KEY = "lock:reminders"
LOCK_SECONDS = 120


async def send_reminders(payload: dict[str, str] | None = None) -> None:
    """Background job. A lock lets only one worker do the round at a time."""
    redis = get_redis()
    if not await redis.set(LOCK_KEY, "1", nx=True, ex=LOCK_SECONDS):
        return
    try:
        async with get_session_factory()() as db:
            now = schedule.local_now()
            await start_doses(db, now)
            await follow_up_doses(db, now)
            await remind_about_visits(db, now)
            await remind_about_checks(db, now)
            await remind_about_refills(db, now)
            await delete_old_demos(db)
            await db.commit()
    finally:
        await redis.delete(LOCK_KEY)


async def start_doses(db: AsyncSession, now: datetime) -> None:
    """Create a waiting row for each dose now due. An existing row is never touched."""
    rows = await db.execute(
        select(Medicine, PatientProfile)
        .join(PatientProfile, PatientProfile.patient_id == Medicine.patient_id)
        .where(Medicine.stopped_at.is_(None))
    )
    new_rows = []
    for medicine, profile in rows:
        meals = schedule.MealTimes(profile.breakfast_at, profile.lunch_at, profile.dinner_at)
        for slot in schedule.slots_on(medicine, now.date()):
            due_time = schedule.due_at(now.date(), slot, medicine, meals)
            if not due_time <= now < due_time + schedule.ANSWER_WINDOW:
                continue
            new_rows.append(
                {
                    "id": uuid4(),
                    "created_at": utc_now(),
                    "patient_id": medicine.patient_id,
                    "medicine_id": medicine.id,
                    "due_on": now.date(),
                    "slot": slot,
                    "status": DoseStatus.WAITING,
                    "reminders_sent": 0,
                }
            )
    if new_rows:
        await db.execute(insert(DoseLog).values(new_rows).on_conflict_do_nothing())


async def follow_up_doses(db: AsyncSession, now: datetime) -> None:
    rows = await db.execute(
        select(DoseLog, Medicine.name)
        .join(Medicine, Medicine.id == DoseLog.medicine_id)
        .where(DoseLog.status == DoseStatus.WAITING, Medicine.stopped_at.is_(None))
        .with_for_update(of=DoseLog)
    )
    to_remind: dict[UUID, list[str]] = defaultdict(list)
    unanswered: dict[UUID, list[str]] = defaultdict(list)
    for log, medicine_name in rows:
        waited_long_enough = (
            log.last_reminded_at is None or now - log.last_reminded_at >= REPEAT_AFTER
        )
        if not waited_long_enough:
            continue
        if log.reminders_sent < MAX_REMINDERS:
            log.reminders_sent += 1
            log.last_reminded_at = now
            to_remind[log.patient_id].append(medicine_name)
        else:
            log.status = DoseStatus.NO_ANSWER
            unanswered[log.patient_id].append(medicine_name)

    for patient_id, names in to_remind.items():
        await notify(db, patient_id, "Time for your medicine", ", ".join(sorted(names)), "/today")
    for patient_id, names in unanswered.items():
        await tell_family(db, patient_id, names)


async def tell_family(db: AsyncSession, patient_id: UUID, medicine_names: list[str]) -> None:
    patient = await db.get_one(User, patient_id)
    body = (
        f"{', '.join(sorted(medicine_names))}: not confirmed. "
        "It may have been taken, so ask before suggesting another dose."
    )
    for carer_id in await care.list_linked(db, patient_id, Role.FAMILY):
        await notify(
            db, carer_id, f"No answer from {patient.full_name}", body, f"/care/{patient_id}"
        )
