"""Made-up people for the "Try the demo" button. None of this is about a real person."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    CareLink,
    CareTask,
    CheckKind,
    Diet,
    DoctorNote,
    DoseLog,
    DoseStatus,
    DressingChange,
    FoodTiming,
    Medicine,
    Notification,
    OrderStatus,
    Paper,
    PaperStatus,
    PatientProfile,
    Pharmacy,
    PharmacyOrder,
    Question,
    Reading,
    Role,
    Slot,
    SugarMoment,
    Symptom,
    User,
    Visit,
    utc_now,
)
from app.schemas import MedicineIn
from app.services import demo_pharmacies, medicines, pharmacies, schedule, stock, visits
from app.services.security import hash_password, new_secret

TAKEN, SKIPPED, NO_ANSWER = DoseStatus.TAKEN, DoseStatus.SKIPPED, DoseStatus.NO_ANSWER
# Days ago -> what happened, for doses that were not simply taken.
RAMESH_NIGHTS = {8: SKIPPED, 7: NO_ANSWER, 6: SKIPPED, 4: NO_ANSWER, 3: NO_ANSWER, 1: SKIPPED}
RAMESH_MORNINGS = {5: NO_ANSWER}
SUNITA_MORNINGS = {2: SKIPPED}
# Days ago -> what was measured.
PRESSURES = {12: (134, 84), 10: (132, 82), 8: (136, 85), 5: (141, 88), 3: (144, 90), 1: (147, 91)}
SUGARS = {11: 118, 9: 124, 7: 121, 5: 129, 3: 133, 1: 127}
DRESSING_PAIN = {11: 6, 9: 5, 7: 5, 5: 4, 3: 3}
KEEP_DEMO_FOR = timedelta(days=1)
DEMO_MEALS = schedule.MealTimes(time(8), time(13), time(21))
CITY_HOSPITAL = "City Hospital (made up)"


def make_user(name: str, role: Role, workplace: str = "") -> User:
    return User(
        id=uuid4(),
        email=f"demo-{uuid4().hex[:12]}@example.com",
        password_hash=hash_password(new_secret()),
        full_name=name,
        role=role,
        workplace=workplace,
        is_approved=True,
        is_demo=True,
    )


async def add_medicine(
    db: AsyncSession, patient: User, request: MedicineIn, paper: Paper | None = None
) -> Medicine:
    medicine = await medicines.build_medicine(db, patient.id, request, paper.id if paper else None)
    medicine.id = uuid4()
    db.add(medicine)
    await db.flush()
    return medicine


def add_history(
    db: AsyncSession, medicine: Medicine, exceptions: dict[Slot, dict[int, DoseStatus]]
) -> None:
    now = schedule.local_now()
    day = medicine.starts_on
    while day <= now.date():
        for slot in schedule.slots_on(medicine, day):
            if now < schedule.due_at(day, slot, medicine, DEMO_MEALS) + schedule.ANSWER_WINDOW:
                continue
            days_ago = (now.date() - day).days
            status = exceptions.get(slot, {}).get(days_ago, TAKEN)
            due_time = schedule.due_at(day, slot, medicine, DEMO_MEALS)
            answered_at = None if status is NO_ANSWER else due_time
            db.add(
                DoseLog(
                    patient_id=medicine.patient_id,
                    medicine_id=medicine.id,
                    due_on=day,
                    slot=slot,
                    status=status,
                    answered_at=answered_at,
                )
            )
        day += timedelta(days=1)


def at_local_time(days_from_now: int, hour: int) -> datetime:
    now = schedule.local_now()
    return datetime.combine(
        now.date() + timedelta(days=days_from_now), time(hour), tzinfo=now.tzinfo
    )


async def delete_old_demos(db: AsyncSession) -> None:
    """Everything a demo person owns in SQL goes with them (ON DELETE CASCADE)."""
    await db.execute(delete(User).where(User.is_demo, User.created_at < utc_now() - KEEP_DEMO_FOR))


async def create_demo(db: AsyncSession, role: Role) -> User:
    """Each visitor gets their own set of people, so nobody sees another visitor's changes."""
    await demo_pharmacies.make_sure_they_exist(db)
    ramesh = make_user("Ramesh K.", Role.PATIENT)
    sunita = make_user("Sunita P.", Role.PATIENT)
    people = {
        Role.PATIENT: ramesh,
        Role.DOCTOR: make_user("Dr. Asha (demo)", Role.DOCTOR, CITY_HOSPITAL),
        Role.STAFF: make_user("Nurse Joy (demo)", Role.STAFF, "Lakeside Heart Clinic (made up)"),
        Role.PHARMACIST: make_user("Imran (demo)", Role.PHARMACIST, "Neem Pharmacy (demo)"),
        Role.FAMILY: make_user("Neha", Role.FAMILY),
    }
    db.add_all([*people.values(), sunita])
    await db.flush()
    db.add_all(
        [
            PatientProfile(
                patient_id=ramesh.id,
                birth_date=date(1964, 3, 12),
                blood_group="B+",
                allergies=["Penicillin", "Peanut"],
                conditions=["Type 2 diabetes", "High blood pressure"],
                diet=Diet.VEGETARIAN,
                emergency_name="Neha (daughter)",
                emergency_phone="+91 00000 00000",
                address="12 Garden Road, Andheri East, Mumbai (made up)",
                latitude=demo_pharmacies.HOME[0],
                longitude=demo_pharmacies.HOME[1],
            ),
            PatientProfile(patient_id=sunita.id, birth_date=date(1958, 9, 2), blood_group="O+"),
        ]
    )
    await db.flush()

    doctor = people[Role.DOCTOR]
    await fill_ramesh(db, ramesh, doctor)
    await fill_sunita(db, sunita)
    for patient in (ramesh, sunita):
        for helper in (doctor, people[Role.STAFF]):
            db.add(CareLink(patient_id=patient.id, carer_id=helper.id, role=helper.role))
    db.add(CareLink(patient_id=ramesh.id, carer_id=people[Role.FAMILY].id, role=Role.FAMILY))
    if role is Role.PHARMACIST:
        await fill_pharmacy_desk(db, people[Role.PHARMACIST], ramesh)
    await db.commit()
    return people[role]


async def fill_pharmacy_desk(db: AsyncSession, pharmacist: User, ramesh: User) -> None:
    """This shop belongs to one visitor, so it stays out of other people's searches."""
    pharmacy = Pharmacy(
        owner_id=pharmacist.id,
        name="Neem Pharmacy (demo)",
        address="5 Temple Road, Andheri East, Mumbai (made up)",
        phone="+91 00000 00000",
        pin_code="400069",
        latitude=demo_pharmacies.HOME[0] + 0.004,
        longitude=demo_pharmacies.HOME[1] - 0.003,
        opens_at=time(9),
        closes_at=time(22),
        delivers=True,
        is_listed=False,
        is_demo=True,
    )
    db.add(pharmacy)
    await db.flush()
    needed = await pharmacies.find_needed(db, ramesh.id, [], days=30)
    db.add(
        PharmacyOrder(
            patient_id=ramesh.id,
            pharmacy_id=pharmacy.id,
            status=OrderStatus.ASKED,
            lines=[need.model_dump(mode="json") for need in needed],
            delivery_address="12 Garden Road, Andheri East, Mumbai (made up)",
        )
    )
    await db.commit()
    await stock.save_lines(db, pharmacy.id, demo_pharmacies.EVERYTHING)


async def fill_ramesh(db: AsyncSession, ramesh: User, doctor: User) -> None:
    today = schedule.local_now().date()
    home_since = today - timedelta(days=13)
    paper = Paper(
        patient_id=ramesh.id,
        status=PaperStatus.CONFIRMED,
        hospital=CITY_HOSPITAL,
        doctor_name="Dr. Asha",
        checked_by_staff=True,
        reason="Pneumonia (made-up patient)",
        warning_signs=["Trouble breathing", "Chest pain", "Fever comes back"],
    )
    db.add(paper)
    await db.flush()
    metformin = await add_medicine(
        db,
        ramesh,
        MedicineIn(
            name="Metformin", strength="500 mg", morning=1, night=1,
            food_timing=FoodTiming.WITH_FOOD, starts_on=home_since, stock=6,
        ),
        paper,
    )  # fmt: skip
    amlodipine = await add_medicine(
        db,
        ramesh,
        MedicineIn(name="Amlodipine", strength="5 mg", morning=1, starts_on=home_since, stock=16),
        paper,
    )
    azithromycin = await add_medicine(
        db,
        ramesh,
        MedicineIn(
            name="Azithromycin", strength="500 mg", morning=1, food_timing=FoodTiming.AFTER_FOOD,
            starts_on=home_since, ends_on=home_since + timedelta(days=4), stock=0,
        ),
        paper,
    )  # fmt: skip
    await add_medicine(
        db,
        ramesh,
        MedicineIn(name="Simvastatin", strength="20 mg", night=1, starts_on=today, stock=30),
    )
    add_history(db, metformin, {Slot.NIGHT: RAMESH_NIGHTS})
    add_history(db, amlodipine, {Slot.MORNING: RAMESH_MORNINGS})
    add_history(db, azithromycin, {})
    await add_home_checks(db, ramesh, home_since)
    doctor_visit = Visit(
        patient_id=ramesh.id,
        title="Doctor visit",
        place="Dr. Asha's clinic",
        starts_at=at_local_time(2, 11),
    )
    db.add_all(
        [
            Visit(
                patient_id=ramesh.id, title="Blood sugar test", place="City lab",
                starts_at=at_local_time(-3, 8), is_done=True,
            ),
            Visit(
                patient_id=ramesh.id, title="Breathing check", place="City hospital",
                starts_at=at_local_time(-1, 16),
            ),
            doctor_visit,
            Visit(
                patient_id=ramesh.id, title="Chest X-ray", place="City hospital",
                starts_at=at_local_time(16, 10),
            ),
            Notification(
                user_id=ramesh.id, title="Doctor visit in 3 days", link="/visits",
                body=visits.day_and_place(doctor_visit), created_at=at_local_time(-1, 8),
            ),
            Symptom(
                patient_id=ramesh.id, noted_on=today - timedelta(days=6),
                description="Felt dizzy when I stood up in the morning",
            ),
            Symptom(
                patient_id=ramesh.id, noted_on=today - timedelta(days=3),
                description="Tummy upset after the night tablet",
            ),
            Question(
                patient_id=ramesh.id,
                body="The night sugar tablet upsets my stomach. What should I do?",
            ),
            Question(patient_id=ramesh.id, body="When can I start my morning walks again?"),
            DoctorNote(
                patient_id=ramesh.id, doctor_id=doctor.id,
                body="Please bring all your medicine strips to the next visit, old ones too.",
            ),
        ]
    )  # fmt: skip


async def add_home_checks(db: AsyncSession, ramesh: User, home_since: date) -> None:
    pressure = CareTask(
        patient_id=ramesh.id, kind=CheckKind.BLOOD_PRESSURE, title="Blood pressure",
        instructions="Sit quietly for 5 minutes first.", starts_on=home_since,
    )  # fmt: skip
    sugar = CareTask(
        patient_id=ramesh.id, kind=CheckKind.BLOOD_SUGAR, title="Blood sugar",
        instructions="Before breakfast.", every_days=2, starts_on=home_since,
    )  # fmt: skip
    dressing = CareTask(
        patient_id=ramesh.id, kind=CheckKind.DRESSING, title="Left shin wound",
        instructions="Wash hands. Use a clean pad. Keep it dry.", every_days=2,
        starts_on=home_since, ends_on=home_since + timedelta(days=24),
    )  # fmt: skip
    db.add_all([pressure, sugar, dressing])
    await db.flush()
    for days_ago, (upper, lower) in PRESSURES.items():
        db.add(
            Reading(
                patient_id=ramesh.id, kind=CheckKind.BLOOD_PRESSURE,
                measured_at=at_local_time(-days_ago, 7), systolic=upper, diastolic=lower,
            )
        )  # fmt: skip
    for days_ago, sugar_number in SUGARS.items():
        db.add(
            Reading(
                patient_id=ramesh.id, kind=CheckKind.BLOOD_SUGAR,
                measured_at=at_local_time(-days_ago, 7), sugar_mg_dl=sugar_number,
                sugar_moment=SugarMoment.BEFORE_FOOD,
            )
        )  # fmt: skip
    for days_ago, pain in DRESSING_PAIN.items():
        db.add(
            DressingChange(
                patient_id=ramesh.id, task_id=dressing.id, pain=pain, signs=[],
                changed_at=at_local_time(-days_ago, 10),
            )
        )  # fmt: skip


async def fill_sunita(db: AsyncSession, sunita: User) -> None:
    home_since = schedule.local_now().date() - timedelta(days=5)
    db.add(
        Paper(
            patient_id=sunita.id,
            status=PaperStatus.CONFIRMED,
            reason="Blood clot in the leg (made-up patient)",
            warning_signs=["Bleeding that does not stop", "Trouble breathing"],
        )
    )
    warfarin = await add_medicine(
        db,
        sunita,
        MedicineIn(name="Warfarin", strength="3 mg", night=1, starts_on=home_since, stock=24),
    )
    iron = await add_medicine(
        db,
        sunita,
        MedicineIn(name="Iron", strength="200 mg", morning=1, starts_on=home_since, stock=4),
    )
    add_history(db, warfarin, {})
    add_history(db, iron, {Slot.MORNING: SUNITA_MORNINGS})
    db.add(
        Visit(
            patient_id=sunita.id, title="INR blood test", place="City lab",
            starts_at=at_local_time(1, 9),
        )
    )  # fmt: skip