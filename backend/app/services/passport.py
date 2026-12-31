"""The health passport: one honest picture of a patient, from every hospital."""

from collections import Counter
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound
from app.models import CheckKind, HealthRecord, Medicine, Paper, PaperStatus, User
from app.schemas import PassportMedicine, PassportOut, PassportPaper, RecordOut
from app.services import home_checks, medicines, papers, profiles, safety_check, schedule, summary

TAKEN_DAYS = 30


async def list_records(db: AsyncSession, patient_id: UUID) -> list[HealthRecord]:
    rows = await db.scalars(
        select(HealthRecord)
        .where(HealthRecord.patient_id == patient_id)
        .order_by(HealthRecord.taken_on.desc(), HealthRecord.created_at.desc())
        .limit(100)
    )
    return list(rows)


async def get_record(db: AsyncSession, patient_id: UUID, record_id: UUID) -> HealthRecord:
    record = await db.get(HealthRecord, record_id)
    if record is None or record.patient_id != patient_id:
        raise NotFound("We could not find that record.")
    return record


def to_passport_medicine(
    medicine: Medicine, paper: Paper | None, counts: Counter, is_current: bool
) -> PassportMedicine:
    tablets = schedule.tablets_a_day(medicine)
    return PassportMedicine(
        id=medicine.id,
        name=medicine.name,
        strength=medicine.strength,
        written_as=schedule.written_as(medicine),
        food_timing=medicine.food_timing,
        tablets_a_day=tablets,
        amount_a_day=safety_check.amount_a_day(medicine.strength, tablets),
        since=medicine.starts_on,
        until=(
            medicine.stopped_at.astimezone(schedule.get_settings().timezone).date()
            if medicine.stopped_at
            else medicine.ends_on
        ),
        is_current=is_current,
        hospital=paper.hospital if paper else "",
        doctor_name=paper.doctor_name if paper else "",
        checked_by_staff=paper.checked_by_staff if paper else False,
        doses_due=counts.total(),
        doses_taken=counts["taken"],
    )


def to_passport_paper(paper: Paper) -> PassportPaper:
    return PassportPaper(
        id=paper.id,
        created_at=paper.created_at,
        status=paper.status,
        hospital=paper.hospital,
        doctor_name=paper.doctor_name,
        reason=paper.reason,
        has_file=paper.file_key is not None,
        decision_note=paper.decision_note,
    )


async def build_passport(db: AsyncSession, patient: User) -> PassportOut:
    today = schedule.local_now().date()
    first_day = today - timedelta(days=TAKEN_DAYS - 1)
    profile = await profiles.get_profile(db, patient.id)
    meals = await medicines.get_meal_times(db, patient.id)
    all_medicines = await medicines.list_medicines(db, patient.id, include_stopped=True)
    logs = await medicines.load_logs(db, patient.id, first_day, today)
    all_papers = await papers.list_papers(db, patient.id)
    paper_by_id = {paper.id: paper for paper in all_papers}

    rows = []
    for medicine in all_medicines:
        is_current = schedule.is_running(medicine, today)
        counts = summary.count_doses(medicine, logs, first_day, today, meals)
        rows.append(
            to_passport_medicine(medicine, paper_by_id.get(medicine.paper_id), counts, is_current)
        )
    rows.sort(key=lambda row: not row.is_current)

    readings = await home_checks.list_readings(db, patient.id, home_checks.HISTORY_DAYS)
    latest = [
        next((reading for reading in readings if reading.kind is kind), None)
        for kind in (CheckKind.BLOOD_PRESSURE, CheckKind.BLOOD_SUGAR)
    ]
    known_papers = [paper for paper in all_papers if paper.status is not PaperStatus.FAILED]
    return PassportOut(
        patient_id=patient.id,
        patient_name=patient.full_name,
        profile=profiles.to_profile_out(profile),
        hospitals=sorted({paper.hospital for paper in known_papers if paper.hospital}),
        medicines=rows,
        flags=await safety_check.check_current_medicines(db, patient.id),
        papers=[to_passport_paper(paper) for paper in known_papers],
        records=[RecordOut.model_validate(record) for record in await list_records(db, patient.id)],
        latest_readings=[
            home_checks.to_reading_out(reading, profile) for reading in latest if reading
        ],
    )
