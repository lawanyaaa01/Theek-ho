"""The one-page summary a doctor or family member reads."""

from collections import Counter
from datetime import date, timedelta
from itertools import combinations
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    DoctorNote,
    DoseLog,
    Medicine,
    Paper,
    PaperStatus,
    Question,
    Symptom,
    User,
)
from app.schemas import (
    MedicineTotals,
    NoteOut,
    PairOut,
    PatientCard,
    QuestionOut,
    SummaryOut,
    SymptomOut,
)
from app.services import medicines, schedule
from app.services.drug_facts import look_up
from app.services.home_checks import find_attention
from app.services.papers import latest_confirmed
from app.services.visits import list_visits

SUMMARY_DAYS = 14
CARD_DAYS = 7


def count_doses(
    medicine: Medicine,
    logs: dict[medicines.LogKey, DoseLog],
    first_day: date,
    last_day: date,
    meals: schedule.MealTimes,
) -> Counter:
    now = schedule.local_now()
    counts: Counter = Counter()
    for offset in range((last_day - first_day).days + 1):
        day = first_day + timedelta(days=offset)
        for slot in schedule.slots_on(medicine, day):
            status = schedule.dose_status(
                logs.get((medicine.id, day, slot)), medicine, day, slot, now, meals
            )
            if status in ("taken", "skipped", "no_answer"):
                counts[status] += 1
    return counts


def number_of_doses(count: int) -> str:
    return "1 dose" if count == 1 else f"{count} doses"


async def cautions_between(db: AsyncSession, names: list[str]) -> list[PairOut]:
    facts = await look_up(db, names)
    pairs = [facts.check_pair(first, second) for first, second in combinations(names, 2)]
    return [pair for pair in pairs if pair.level not in ("none_listed", "unknown")]


async def list_symptoms(db: AsyncSession, patient_id: UUID) -> list[SymptomOut]:
    rows = await db.scalars(
        select(Symptom)
        .where(Symptom.patient_id == patient_id)
        .order_by(Symptom.noted_on.desc(), Symptom.created_at.desc())
        .limit(20)
    )
    return [SymptomOut.model_validate(row) for row in rows]


async def list_questions(db: AsyncSession, patient_id: UUID) -> list[QuestionOut]:
    rows = await db.scalars(
        select(Question).where(Question.patient_id == patient_id).order_by(Question.created_at)
    )
    return [QuestionOut.model_validate(row) for row in rows]


async def list_notes(db: AsyncSession, patient_id: UUID) -> list[NoteOut]:
    rows = await db.execute(
        select(DoctorNote, User.full_name)
        .join(User, User.id == DoctorNote.doctor_id)
        .where(DoctorNote.patient_id == patient_id)
        .order_by(DoctorNote.created_at.desc())
        .limit(20)
    )
    return [
        NoteOut(id=note.id, doctor_name=name, body=note.body, created_at=note.created_at)
        for note, name in rows
    ]


async def build_summary(db: AsyncSession, patient: User) -> SummaryOut:
    last_day = schedule.local_now().date()
    first_day = last_day - timedelta(days=SUMMARY_DAYS - 1)
    patient_medicines = await medicines.list_medicines(db, patient.id, include_stopped=True)
    logs = await medicines.load_logs(db, patient.id, first_day, last_day)
    meals = await medicines.get_meal_times(db, patient.id)
    paper = await latest_confirmed(db, patient.id)

    totals = []
    for medicine in patient_medicines:
        counts = count_doses(medicine, logs, first_day, last_day, meals)
        is_running = schedule.is_running(medicine, last_day)
        if not is_running and not counts:
            continue  # It ended before these days, so it says nothing about them.
        totals.append(
            MedicineTotals(
                medicine_id=medicine.id,
                name=medicine.name,
                strength=medicine.strength,
                written_as=schedule.written_as(medicine),
                due=counts.total(),
                taken=counts["taken"],
                skipped=counts["skipped"],
                no_answer=counts["no_answer"],
                is_running=is_running,
            )
        )

    current = [m for m in patient_medicines if schedule.is_running(m, last_day)]
    return SummaryOut(
        patient_id=patient.id,
        patient_name=patient.full_name,
        reason=paper.reason if paper else "",
        from_day=first_day,
        to_day=last_day,
        grid=medicines.build_grid(patient_medicines, logs, first_day, last_day, meals),
        medicines=totals,
        pairs=await cautions_between(db, [medicine.name for medicine in current]),
        questions=await list_questions(db, patient.id),
        symptoms=await list_symptoms(db, patient.id),
        visits=await list_visits(db, patient.id),
        notes=await list_notes(db, patient.id),
    )


async def has_paper_waiting(db: AsyncSession, patient_id: UUID) -> bool:
    waiting = await db.scalar(
        select(Paper.id)
        .where(Paper.patient_id == patient_id, Paper.status == PaperStatus.NEEDS_DOCTOR)
        .limit(1)
    )
    return waiting is not None


async def build_card(db: AsyncSession, patient: User) -> PatientCard:
    last_day = schedule.local_now().date()
    first_day = last_day - timedelta(days=CARD_DAYS - 1)
    patient_medicines = await medicines.list_medicines(db, patient.id, include_stopped=True)
    logs = await medicines.load_logs(db, patient.id, first_day, last_day)
    meals = await medicines.get_meal_times(db, patient.id)
    counts: Counter = Counter()
    for medicine in patient_medicines:
        counts += count_doses(medicine, logs, first_day, last_day, meals)

    attention = []
    if counts["no_answer"]:
        attention.append(f"{number_of_doses(counts['no_answer'])} with no answer this week")
    if counts["skipped"]:
        attention.append(f"{number_of_doses(counts['skipped'])} skipped this week")
    for medicine in patient_medicines:
        days_left = schedule.days_of_stock_left(medicine)
        is_needed = schedule.is_running(medicine, last_day + timedelta(days=1))
        if is_needed and days_left is not None and days_left <= medicines.LOW_STOCK_DAYS:
            attention.append(f"{medicine.name}: about {days_left} days left")

    attention.extend(await find_attention(db, patient.id))
    if await has_paper_waiting(db, patient.id):
        attention.insert(0, "Prescription waiting for a doctor")

    visits = await list_visits(db, patient.id)
    attention.extend(f"{visit.title}: not confirmed" for visit in visits if visit.is_unconfirmed)
    upcoming = [visit for visit in visits if not visit.is_done and not visit.is_unconfirmed]
    paper = await latest_confirmed(db, patient.id)
    return PatientCard(
        id=patient.id,
        name=patient.full_name,
        reason=paper.reason if paper else "",
        doses_due=counts.total(),
        doses_taken=counts["taken"],
        needs_attention=attention,
        next_visit=upcoming[0] if upcoming else None,
        grid=medicines.build_grid(patient_medicines, logs, first_day, last_day, meals),
    )