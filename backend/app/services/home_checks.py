"""Blood pressure, blood sugar and dressings: what is due, what was measured, what to notice."""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import FileRejected, NotFound
from app.models import (
    CareTask,
    CheckKind,
    DressingChange,
    PatientProfile,
    Reading,
    Role,
    User,
    utc_now,
)
from app.schemas import (
    CareTaskIn,
    CareTaskOut,
    DressingOut,
    HomeChecksOut,
    Insight,
    ReadingAdvice,
    ReadingIn,
    ReadingOut,
    SignOut,
)
from app.services import care, profiles, schedule
from app.services.notify import notify
from app.services.reading_advice import WOUND_SIGNS, advise, advise_wound
from app.services.visits import local_time

HISTORY_DAYS = 30
REMIND_FROM = time(8, 0)
ATTENTION_DAYS = 3
WORTH_SAYING = {CheckKind.BLOOD_PRESSURE: 5, CheckKind.BLOOD_SUGAR: 15}


def to_reading_out(reading: Reading, profile: PatientProfile) -> ReadingOut:
    return ReadingOut(
        id=reading.id,
        kind=reading.kind,
        measured_at=reading.measured_at,
        systolic=reading.systolic,
        diastolic=reading.diastolic,
        pulse=reading.pulse,
        sugar_mg_dl=reading.sugar_mg_dl,
        sugar_moment=reading.sugar_moment,
        advice=advise(reading, profile),
    )


def to_dressing_out(change: DressingChange) -> DressingOut:
    return DressingOut(
        id=change.id,
        task_id=change.task_id,
        changed_at=change.changed_at,
        pain=change.pain,
        signs=[WOUND_SIGNS[sign] for sign in change.signs],
        note=change.note,
        has_photo=change.photo_key is not None,
    )


def next_due_on(task: CareTask, last_done_at: datetime | None) -> date | None:
    if last_done_at is None:
        due_on = task.starts_on
    else:
        due_on = max(
            task.starts_on, local_time(last_done_at).date() + timedelta(days=task.every_days)
        )
    return None if task.ends_on and due_on > task.ends_on else due_on


def to_task_out(task: CareTask, last_done_at: datetime | None, today: date) -> CareTaskOut:
    due_on = next_due_on(task, last_done_at)
    return CareTaskOut(
        id=task.id,
        kind=task.kind,
        title=task.title,
        instructions=task.instructions,
        every_days=task.every_days,
        ends_on=task.ends_on,
        last_done_at=last_done_at,
        next_due_on=due_on,
        is_due=due_on is not None and due_on <= today,
        days_late=max((today - due_on).days, 0) if due_on else 0,
    )


async def list_readings(db: AsyncSession, patient_id: UUID, days: int) -> Sequence[Reading]:
    rows = await db.scalars(
        select(Reading)
        .where(
            Reading.patient_id == patient_id,
            Reading.measured_at >= utc_now() - timedelta(days=days),
        )
        .order_by(Reading.measured_at.desc())
        .limit(300)
    )
    return rows.all()


async def list_tasks(db: AsyncSession, patient_id: UUID) -> list[CareTaskOut]:
    tasks = await db.scalars(
        select(CareTask)
        .where(CareTask.patient_id == patient_id, CareTask.is_active)
        .order_by(CareTask.created_at)
    )
    last_readings = await db.execute(
        select(Reading.kind, func.max(Reading.measured_at))
        .where(Reading.patient_id == patient_id)
        .group_by(Reading.kind)
    )
    last_changes = await db.execute(
        select(DressingChange.task_id, func.max(DressingChange.changed_at))
        .where(DressingChange.patient_id == patient_id)
        .group_by(DressingChange.task_id)
    )
    last_done = {key: moment for rows in (last_readings, last_changes) for key, moment in rows}
    today = schedule.local_now().date()
    return [
        to_task_out(task, last_done.get(task.id) or last_done.get(task.kind), today)
        for task in tasks
    ]


async def list_dressings(db: AsyncSession, patient_id: UUID) -> Sequence[DressingChange]:
    rows = await db.scalars(
        select(DressingChange)
        .where(DressingChange.patient_id == patient_id)
        .order_by(DressingChange.changed_at.desc())
        .limit(40)
    )
    return rows.all()


async def get_home_checks(db: AsyncSession, patient_id: UUID) -> HomeChecksOut:
    profile = await profiles.get_profile(db, patient_id)
    readings = await list_readings(db, patient_id, HISTORY_DAYS)
    return HomeChecksOut(
        tasks=await list_tasks(db, patient_id),
        readings=[to_reading_out(reading, profile) for reading in readings],
        dressings=[to_dressing_out(change) for change in await list_dressings(db, patient_id)],
        insights=find_insights(readings, utc_now()),
        wound_signs=[SignOut(key=key, label=label) for key, label in WOUND_SIGNS.items()],
    )


def find_insights(readings: Sequence[Reading], now: datetime) -> list[Insight]:
    """Compares this week with the week before. Plain averages, no AI."""
    insights = []
    week_ago, two_weeks_ago = now - timedelta(days=7), now - timedelta(days=14)
    for kind, name, unit in (
        (CheckKind.BLOOD_PRESSURE, "upper blood pressure number", ""),
        (CheckKind.BLOOD_SUGAR, "sugar", " mg/dL"),
    ):
        of_kind = [reading for reading in readings if reading.kind is kind]
        numbers = [(r.measured_at, r.systolic or r.sugar_mg_dl) for r in of_kind]
        this_week = [number for at, number in numbers if at >= week_ago]
        last_week = [number for at, number in numbers if two_weeks_ago <= at < week_ago]
        if len(this_week) < 2 or len(last_week) < 2:
            continue
        now_average = round(sum(this_week) / len(this_week))
        before_average = round(sum(last_week) / len(last_week))
        change = now_average - before_average
        if abs(change) < WORTH_SAYING[kind]:
            continue
        went_up = change > 0
        insights.append(
            Insight(
                noticed=f"Your average {name} went from {before_average} to {now_average}{unit} "
                "in a week.",
                why_it_matters=(
                    "A slow rise is easy to miss from one number."
                    if went_up
                    else "Doctors look at the direction, not only at one number."
                ),
                suggestion=(
                    "Show this to your doctor. Do not change a medicine on your own."
                    if went_up
                    else "Keep measuring, and show your doctor at the next visit."
                ),
            )
        )
    return insights


async def add_reading(
    db: AsyncSession, patient: User, user: User, request: ReadingIn
) -> ReadingOut:
    reading = Reading(
        patient_id=patient.id,
        recorded_by=user.id,
        **request.model_dump(exclude={"measured_at", "sugar_moment"}),
        sugar_moment=request.sugar_moment if request.kind is CheckKind.BLOOD_SUGAR else None,
        measured_at=min(request.measured_at or utc_now(), utc_now()),
    )
    db.add(reading)
    await db.flush()
    result = to_reading_out(reading, await profiles.get_profile(db, patient.id))
    if result.advice.level in ("urgent", "low"):
        numbers = (
            f"{reading.systolic}/{reading.diastolic}"
            if reading.kind is CheckKind.BLOOD_PRESSURE
            else f"{reading.sugar_mg_dl} mg/dL"
        )
        await tell_helpers(db, patient, user, f"{result.advice.title}: {numbers}")
    await db.commit()
    return result


async def tell_helpers(db: AsyncSession, patient: User, user: User, problem: str) -> None:
    for helper_id in await care.list_linked(db, patient.id, Role.DOCTOR, Role.FAMILY):
        if helper_id != user.id:
            await notify(
                db,
                helper_id,
                "Please call today",
                f"{patient.full_name}. {problem}",
                f"/care/{patient.id}",
            )


async def add_task(db: AsyncSession, patient_id: UUID, request: CareTaskIn) -> CareTaskOut:
    today = schedule.local_now().date()
    task = CareTask(
        patient_id=patient_id,
        **request.model_dump(exclude={"starts_on"}),
        starts_on=request.starts_on or today,
    )
    db.add(task)
    await db.commit()
    return next(found for found in await list_tasks(db, patient_id) if found.id == task.id)


async def get_task(db: AsyncSession, patient_id: UUID, task_id: UUID) -> CareTask:
    task = await db.get(CareTask, task_id)
    if task is None or task.patient_id != patient_id or not task.is_active:
        raise NotFound("We could not find that check.")
    return task


async def stop_task(db: AsyncSession, patient_id: UUID, task_id: UUID) -> None:
    task = await get_task(db, patient_id, task_id)
    task.is_active = False
    await db.commit()


async def add_dressing(
    db: AsyncSession, patient: User, user: User, change: DressingChange
) -> tuple[DressingOut, ReadingAdvice | None]:
    task = await get_task(db, patient.id, change.task_id)
    if task.kind is not CheckKind.DRESSING:
        raise NotFound("That is not a dressing.")
    change.signs = sorted(set(change.signs))
    if unknown := set(change.signs) - set(WOUND_SIGNS):
        raise FileRejected(f"Unknown sign: {', '.join(sorted(unknown))}.")
    db.add(change)
    await db.flush()
    advice = advise_wound(change.signs)
    if advice:
        signs = ", ".join(WOUND_SIGNS[sign].lower() for sign in change.signs)
        await tell_helpers(db, patient, user, f"{task.title}: {signs}")
    await db.commit()
    return to_dressing_out(change), advice


async def get_dressing(db: AsyncSession, patient_id: UUID, change_id: UUID) -> DressingChange:
    change = await db.get(DressingChange, change_id)
    if change is None or change.patient_id != patient_id:
        raise NotFound("We could not find that dressing change.")
    return change


async def find_attention(db: AsyncSession, patient_id: UUID) -> list[str]:
    """Short reasons for a doctor to call, from the last few days."""
    profile = await profiles.get_profile(db, patient_id)
    reasons = []
    for reading in await list_readings(db, patient_id, ATTENTION_DAYS):
        advice = advise(reading, profile)
        if advice.level in ("urgent", "low"):
            number = reading.sugar_mg_dl or f"{reading.systolic}/{reading.diastolic}"
            reasons.append(f"{advice.title}: {number}")
    since = utc_now() - timedelta(days=ATTENTION_DAYS)
    if any(
        change.signs and change.changed_at >= since
        for change in await list_dressings(db, patient_id)
    ):
        reasons.append("Wound: possible infection signs")
    reasons.extend(
        f"{task.title}: {task.days_late} days late"
        for task in await list_tasks(db, patient_id)
        if task.days_late >= 2
    )
    return reasons


async def remind_about_checks(db: AsyncSession, now: datetime) -> None:
    """Once a day, and only when something is due."""
    today = now.date()
    if now.time() < REMIND_FROM:
        return
    tasks = await db.scalars(
        select(CareTask).where(
            CareTask.is_active,
            CareTask.starts_on <= today,
            CareTask.reminded_on.is_distinct_from(today),
        )
    )
    due_by_patient: dict[UUID, list[CareTask]] = {}
    for task in tasks.all():
        due_by_patient.setdefault(task.patient_id, []).append(task)
    for patient_id, patient_tasks in due_by_patient.items():
        due_ids = {task.id for task in await list_tasks(db, patient_id) if task.is_due}
        titles = [task.title for task in patient_tasks if task.id in due_ids]
        for task in patient_tasks:
            task.reminded_on = today
        if titles:
            await notify(db, patient_id, "Due today", ", ".join(titles), "/track")
