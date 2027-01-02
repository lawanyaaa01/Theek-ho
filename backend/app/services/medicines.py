"""Medicines and doses for one patient."""

from collections.abc import Sequence
from datetime import date, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import Conflict, NotFound
from app.models import DoseLog, DoseStatus, Medicine, PatientProfile, Slot, utc_now
from app.schemas import DayOut, DoseOut, GridDay, MedicineIn, MedicineOut
from app.services import catalog, schedule
from app.services.drug_facts import look_up

LogKey = tuple[UUID, date, Slot]
LOW_STOCK_DAYS = 3


async def get_meal_times(db: AsyncSession, patient_id: UUID) -> schedule.MealTimes:
    profile = await db.get_one(PatientProfile, patient_id)
    return schedule.MealTimes(profile.breakfast_at, profile.lunch_at, profile.dinner_at)


async def list_medicines(
    db: AsyncSession, patient_id: UUID, include_stopped: bool = False
) -> Sequence[Medicine]:
    query = select(Medicine).where(Medicine.patient_id == patient_id)
    if not include_stopped:
        query = query.where(Medicine.stopped_at.is_(None))
    return (await db.scalars(query.order_by(Medicine.created_at, Medicine.name))).all()


async def current_medicines(db: AsyncSession, patient_id: UUID) -> list[Medicine]:
    """Active medicines whose course has not finished."""
    today = schedule.local_now().date()
    medicines = await list_medicines(db, patient_id)
    return [m for m in medicines if schedule.is_running(m, today)]


async def get_medicine(db: AsyncSession, patient_id: UUID, medicine_id: UUID) -> Medicine:
    medicine = await db.get(Medicine, medicine_id)
    if medicine is None or medicine.patient_id != patient_id or medicine.stopped_at:
        raise NotFound("We could not find that medicine.")
    return medicine


async def build_medicine(
    db: AsyncSession, patient_id: UUID, request: MedicineIn, paper_id: UUID | None = None
) -> Medicine:
    facts = await look_up(db, [request.name])
    return Medicine(
        patient_id=patient_id,
        paper_id=paper_id,
        catalog_key=facts.find(request.name).catalog_key,
        **request.model_dump(exclude={"starts_on"}),
        starts_on=request.starts_on or schedule.local_now().date(),
    )


def to_medicine_out(medicine: Medicine, meals: schedule.MealTimes) -> MedicineOut:
    known = catalog.medicines_by_key().get(medicine.catalog_key or "")
    today = schedule.local_now().date()
    return MedicineOut.model_validate(medicine).model_copy(
        update={
            "days_left": schedule.days_of_stock_left(medicine),
            "used_for": known["used_for"] if known else None,
            "times": [
                schedule.due_at(today, slot, medicine, meals).time()
                for slot in Slot
                if schedule.tablets_for(medicine, slot) > 0
            ],
        }
    )


async def load_logs(
    db: AsyncSession, patient_id: UUID, first_day: date, last_day: date
) -> dict[LogKey, DoseLog]:
    logs = await db.scalars(
        select(DoseLog).where(
            DoseLog.patient_id == patient_id, DoseLog.due_on.between(first_day, last_day)
        )
    )
    return {(log.medicine_id, log.due_on, log.slot): log for log in logs}


async def get_day(db: AsyncSession, patient_id: UUID, day: date) -> DayOut:
    medicines = await list_medicines(db, patient_id)
    meals = await get_meal_times(db, patient_id)
    logs = await load_logs(db, patient_id, day, day)
    now = schedule.local_now()
    doses = []
    for medicine in medicines:
        for slot in schedule.slots_on(medicine, day):
            log = logs.get((medicine.id, day, slot))
            status = schedule.dose_status(log, medicine, day, slot, now, meals)
            if status == "none":
                continue
            doses.append(
                DoseOut(
                    medicine_id=medicine.id,
                    medicine_name=medicine.name,
                    strength=medicine.strength,
                    tablets=schedule.tablets_for(medicine, slot),
                    food_timing=medicine.food_timing,
                    due_on=day,
                    slot=slot,
                    due_at=schedule.due_at(day, slot, medicine, meals),
                    status=status,
                )
            )
    doses.sort(key=lambda dose: (dose.due_at, dose.medicine_name))
    first_day = min((medicine.starts_on for medicine in medicines), default=None)
    day_number = (day - first_day).days + 1 if first_day and first_day <= day else None
    return DayOut(day=day, day_number=day_number, doses=doses)


async def answer_dose(
    db: AsyncSession,
    patient_id: UUID,
    medicine_id: UUID,
    due_on: date,
    slot: Slot,
    status: DoseStatus,
) -> None:
    """Save one answer. Sending the same answer twice changes nothing the second time."""
    medicine = await get_medicine(db, patient_id, medicine_id)
    if slot not in schedule.slots_on(medicine, due_on):
        raise NotFound("No dose is planned for that time.")
    if due_on > schedule.local_now().date():
        raise Conflict("You can only mark doses for today or earlier.")

    await db.execute(
        insert(DoseLog)
        .values(
            id=uuid4(),
            created_at=utc_now(),
            patient_id=patient_id,
            medicine_id=medicine_id,
            due_on=due_on,
            slot=slot,
            status=DoseStatus.WAITING,
            reminders_sent=0,
        )
        .on_conflict_do_nothing(index_elements=["medicine_id", "due_on", "slot"])
    )
    # The row lock makes two quick taps wait for each other, so stock moves once.
    log = await db.scalar(
        select(DoseLog)
        .where(DoseLog.medicine_id == medicine_id, DoseLog.due_on == due_on, DoseLog.slot == slot)
        .with_for_update()
    )
    tablets = schedule.tablets_for(medicine, slot)
    if status is DoseStatus.TAKEN and log.status is not DoseStatus.TAKEN:
        await change_stock(db, medicine_id, -tablets)
    elif status is not DoseStatus.TAKEN and log.status is DoseStatus.TAKEN:
        await change_stock(db, medicine_id, tablets)

    if status is DoseStatus.WAITING:
        await db.execute(delete(DoseLog).where(DoseLog.id == log.id))
    else:
        log.status = status
        log.answered_at = utc_now()
    await db.commit()


async def change_stock(db: AsyncSession, medicine_id: UUID, change: int) -> None:
    """Done inside the database, so two phones cannot overwrite each other's count."""
    await db.execute(
        update(Medicine)
        .where(Medicine.id == medicine_id, Medicine.stock.is_not(None))
        .values(stock=func.greatest(Medicine.stock + change, 0))
    )


def build_grid(
    medicines: Sequence[Medicine],
    logs: dict[LogKey, DoseLog],
    first_day: date,
    last_day: date,
    meals: schedule.MealTimes,
) -> list[GridDay]:
    """One row per day: the status that most needs attention in each slot."""
    now = schedule.local_now()
    grid = []
    for offset in range((last_day - first_day).days + 1):
        day = first_day + timedelta(days=offset)
        cells = {
            slot.value: schedule.worst_status(
                schedule.dose_status(
                    logs.get((medicine.id, day, slot)), medicine, day, slot, now, meals
                )
                for medicine in medicines
                if slot in schedule.slots_on(medicine, day)
            )
            for slot in Slot
        }
        grid.append(GridDay(day=day, **cells))
    return grid


async def get_history(db: AsyncSession, patient_id: UUID, days: int) -> list[GridDay]:
    last_day = schedule.local_now().date()
    first_day = last_day - timedelta(days=days - 1)
    medicines = await list_medicines(db, patient_id)
    logs = await load_logs(db, patient_id, first_day, last_day)
    meals = await get_meal_times(db, patient_id)
    return build_grid(medicines, logs, first_day, last_day, meals)