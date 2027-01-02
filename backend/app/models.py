"""ORM tables. PostgreSQL holds everything that must never be lost or doubled."""

from datetime import UTC, date, datetime, time
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class Role(StrEnum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    FAMILY = "family"
    STAFF = "staff"
    PHARMACIST = "pharmacist"
    ADMIN = "admin"


class Slot(StrEnum):
    MORNING = "morning"
    NOON = "noon"
    NIGHT = "night"


class FoodTiming(StrEnum):
    ANY_TIME = "any_time"
    BEFORE_FOOD = "before_food"
    WITH_FOOD = "with_food"
    AFTER_FOOD = "after_food"


class DoseStatus(StrEnum):
    WAITING = "waiting"
    TAKEN = "taken"
    SKIPPED = "skipped"
    NO_ANSWER = "no_answer"


class PaperStatus(StrEnum):
    READING = "reading"
    READY = "ready"
    FAILED = "failed"
    NEEDS_DOCTOR = "needs_doctor"
    CONFIRMED = "confirmed"


class Diet(StrEnum):
    ANYTHING = "anything"
    EGGETARIAN = "eggetarian"
    VEGETARIAN = "vegetarian"
    JAIN = "jain"
    VEGAN = "vegan"


class CheckKind(StrEnum):
    BLOOD_PRESSURE = "blood_pressure"
    BLOOD_SUGAR = "blood_sugar"
    DRESSING = "dressing"


class SugarMoment(StrEnum):
    BEFORE_FOOD = "before_food"
    AFTER_FOOD = "after_food"
    ANY_TIME = "any_time"


class RecordKind(StrEnum):
    LAB_REPORT = "lab_report"
    SCAN = "scan"
    PRESCRIPTION = "prescription"
    OTHER = "other"


class ImportStatus(StrEnum):
    WAITING = "waiting"
    DONE = "done"
    FAILED = "failed"


class OrderStatus(StrEnum):
    ASKED = "asked"
    READY = "ready"
    NOT_AVAILABLE = "not_available"
    COLLECTED = "collected"
    CANCELLED = "cancelled"


def text_enum(enum_class: type[StrEnum]) -> Enum:
    return Enum(
        enum_class,
        native_enum=False,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


class Timestamped:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class User(Timestamped, Base):
    __tablename__ = "users"

    # Empty until a patient registered by hospital staff takes over their own account.
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(80))
    role: Mapped[Role] = mapped_column(text_enum(Role))
    workplace: Mapped[str] = mapped_column(String(120), default="")
    licence_number: Mapped[str] = mapped_column(String(40), default="")
    is_approved: Mapped[bool] = mapped_column(default=False)
    is_demo: Mapped[bool] = mapped_column(default=False)


class PatientProfile(Base):
    """What every hospital should know, and what makes the app fit this person's day."""

    __tablename__ = "patient_profiles"

    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    birth_date: Mapped[date | None] = mapped_column(Date)
    blood_group: Mapped[str] = mapped_column(String(3), default="")
    allergies: Mapped[list[str]] = mapped_column(JSON, default=list)
    conditions: Mapped[list[str]] = mapped_column(JSON, default=list)
    diet: Mapped[Diet] = mapped_column(text_enum(Diet), default=Diet.ANYTHING)
    phone: Mapped[str] = mapped_column(String(20), default="")
    emergency_name: Mapped[str] = mapped_column(String(80), default="")
    emergency_phone: Mapped[str] = mapped_column(String(20), default="")
    emergency_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    breakfast_at: Mapped[time] = mapped_column(Time, default=time(8, 0))
    lunch_at: Mapped[time] = mapped_column(Time, default=time(13, 0))
    dinner_at: Mapped[time] = mapped_column(Time, default=time(21, 0))
    address: Mapped[str] = mapped_column(String(200), default="")
    latitude: Mapped[float | None] = mapped_column()
    longitude: Mapped[float | None] = mapped_column()
    # Limits a doctor chose for this person. Empty means the general published ranges.
    systolic_limit: Mapped[int | None] = mapped_column()
    diastolic_limit: Mapped[int | None] = mapped_column()
    sugar_low_limit: Mapped[int | None] = mapped_column()
    sugar_high_limit: Mapped[int | None] = mapped_column()


class RefreshToken(Timestamped, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CareInvite(Timestamped, Base):
    """A short code a patient gives to one helper, or staff give to a new patient."""

    __tablename__ = "care_invites"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[Role] = mapped_column(text_enum(Role))
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # How long the helper can see the patient. Empty means until the patient stops it.
    access_days: Mapped[int | None] = mapped_column()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CareLink(Timestamped, Base):
    """Permission for one person to see one patient. It ends by itself, or when deleted."""

    __tablename__ = "care_links"
    __table_args__ = (UniqueConstraint("patient_id", "carer_id"),)

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    carer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[Role] = mapped_column(text_enum(Role))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Medicine(Timestamped, Base):
    __tablename__ = "medicines"
    __table_args__ = (
        CheckConstraint("morning >= 0 AND noon >= 0 AND night >= 0", name="counts_not_negative"),
        CheckConstraint("stock IS NULL OR stock >= 0", name="stock_not_negative"),
        Index("ix_medicines_patient_stopped", "patient_id", "stopped_at"),
    )

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    strength: Mapped[str] = mapped_column(String(30), default="")
    catalog_key: Mapped[str | None] = mapped_column(String(40))
    morning: Mapped[int] = mapped_column(default=0)
    noon: Mapped[int] = mapped_column(default=0)
    night: Mapped[int] = mapped_column(default=0)
    food_timing: Mapped[FoodTiming] = mapped_column(
        text_enum(FoodTiming), default=FoodTiming.ANY_TIME
    )
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    stock: Mapped[int | None] = mapped_column()
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paper_id: Mapped[UUID | None] = mapped_column(ForeignKey("papers.id", ondelete="SET NULL"))
    refill_reminder_sent: Mapped[bool] = mapped_column(default=False)


class DoseLog(Timestamped, Base):
    """One row per medicine, day and slot. The unique key makes a double tap harmless."""

    __tablename__ = "dose_logs"
    __table_args__ = (
        UniqueConstraint("medicine_id", "due_on", "slot"),
        Index("ix_dose_logs_patient_day", "patient_id", "due_on"),
    )

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    medicine_id: Mapped[UUID] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"))
    due_on: Mapped[date] = mapped_column(Date)
    slot: Mapped[Slot] = mapped_column(text_enum(Slot))
    status: Mapped[DoseStatus] = mapped_column(text_enum(DoseStatus))
    reminders_sent: Mapped[int] = mapped_column(default=0)
    last_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Visit(Timestamped, Base):
    __tablename__ = "visits"
    __table_args__ = (Index("ix_visits_patient_start", "patient_id", "starts_at"),)

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(80))
    place: Mapped[str] = mapped_column(String(120), default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_done: Mapped[bool] = mapped_column(default=False)
    # Every reminder planned up to this moment has been sent or was not needed.
    reminders_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Paper(Timestamped, Base):
    """A prescription or discharge paper, from any hospital."""

    __tablename__ = "papers"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[PaperStatus] = mapped_column(text_enum(PaperStatus))
    file_key: Mapped[str | None] = mapped_column(String(200))
    content_type: Mapped[str | None] = mapped_column(String(50))
    problem: Mapped[str | None] = mapped_column(String(200))
    uploaded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    hospital: Mapped[str] = mapped_column(String(120), default="")
    doctor_name: Mapped[str] = mapped_column(String(80), default="")
    checked_by_staff: Mapped[bool] = mapped_column(default=False)
    # Written by the doctor who accepted a serious caution.
    decision_note: Mapped[str] = mapped_column(String(300), default="")
    reason: Mapped[str] = mapped_column(String(300), default="")
    warning_signs: Mapped[list[str]] = mapped_column(JSON, default=list)


class Symptom(Timestamped, Base):
    __tablename__ = "symptoms"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    noted_on: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(300))


class Question(Timestamped, Base):
    __tablename__ = "questions"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(String(300))


class DoctorNote(Timestamped, Base):
    __tablename__ = "doctor_notes"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text)


class Notification(Timestamped, Base):
    __tablename__ = "notifications"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(String(300))
    link: Mapped[str] = mapped_column(String(100), default="/today")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PushSubscription(Timestamped, Base):
    __tablename__ = "push_subscriptions"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))


class CareTask(Timestamped, Base):
    """Something to check or do at home every few days."""

    __tablename__ = "care_tasks"
    __table_args__ = (CheckConstraint("every_days >= 1", name="every_days_positive"),)

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[CheckKind] = mapped_column(text_enum(CheckKind))
    title: Mapped[str] = mapped_column(String(80))
    instructions: Mapped[str] = mapped_column(String(300), default="")
    every_days: Mapped[int] = mapped_column(default=1)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(default=True)
    reminded_on: Mapped[date | None] = mapped_column(Date)


class Reading(Timestamped, Base):
    """One blood pressure or blood sugar number."""

    __tablename__ = "readings"
    __table_args__ = (Index("ix_readings_patient_time", "patient_id", "measured_at"),)

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    recorded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[CheckKind] = mapped_column(text_enum(CheckKind))
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    systolic: Mapped[int | None] = mapped_column()
    diastolic: Mapped[int | None] = mapped_column()
    pulse: Mapped[int | None] = mapped_column()
    sugar_mg_dl: Mapped[int | None] = mapped_column()
    sugar_moment: Mapped[SugarMoment | None] = mapped_column(text_enum(SugarMoment))


class DressingChange(Timestamped, Base):
    __tablename__ = "dressing_changes"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[UUID] = mapped_column(
        ForeignKey("care_tasks.id", ondelete="CASCADE"), index=True
    )
    recorded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    pain: Mapped[int] = mapped_column()
    signs: Mapped[list[str]] = mapped_column(JSON, default=list)
    note: Mapped[str] = mapped_column(String(300), default="")
    photo_key: Mapped[str | None] = mapped_column(String(200))
    photo_type: Mapped[str | None] = mapped_column(String(50))


class HealthRecord(Timestamped, Base):
    """A report or scan from any hospital. The file is in object storage."""

    __tablename__ = "health_records"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[RecordKind] = mapped_column(text_enum(RecordKind))
    title: Mapped[str] = mapped_column(String(80))
    hospital: Mapped[str] = mapped_column(String(120), default="")
    taken_on: Mapped[date] = mapped_column(Date)
    file_key: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(50))


class Pharmacy(Timestamped, Base):
    __tablename__ = "pharmacies"

    owner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(20))
    pin_code: Mapped[str] = mapped_column(String(6), index=True)
    latitude: Mapped[float] = mapped_column()
    longitude: Mapped[float] = mapped_column()
    opens_at: Mapped[time] = mapped_column(Time)
    closes_at: Mapped[time] = mapped_column(Time)
    delivers: Mapped[bool] = mapped_column(default=False)
    is_listed: Mapped[bool] = mapped_column(default=True)
    is_demo: Mapped[bool] = mapped_column(default=False)
    api_key_hash: Mapped[str | None] = mapped_column(String(64), unique=True)


# Finds shops around a home without looking at every shop in the country.
Index(
    "ix_pharmacies_place",
    func.ll_to_earth(Pharmacy.latitude, Pharmacy.longitude),
    postgresql_using="gist",
)


class Severity(StrEnum):
    MAJOR = "major"
    MODERATE = "moderate"
    MINOR = "minor"
    UNKNOWN = "unknown"


class DrugName(Base):
    """A brand or ingredient from the downloaded lists, and what is inside it."""

    __tablename__ = "drug_names"

    name: Mapped[str] = mapped_column(String(120), primary_key=True)
    ingredients: Mapped[list[str]] = mapped_column(ARRAY(String(120)))
    has_clash_list: Mapped[bool] = mapped_column()


class DrugPair(Base):
    """Two ingredients that affect each other. `first` comes before `second` in the alphabet."""

    __tablename__ = "drug_pairs"

    first: Mapped[str] = mapped_column(String(120), primary_key=True)
    second: Mapped[str] = mapped_column(String(120), primary_key=True)
    severity: Mapped[Severity] = mapped_column(text_enum(Severity))


class Product(Base):
    """One brand and strength, stored once and shared by every pharmacy."""

    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("name", "strength"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    strength: Mapped[str] = mapped_column(String(30))
    # Same ingredient and strength means the same key, whatever the brand.
    match_key: Mapped[str] = mapped_column(String(120), index=True)


class PharmacyStock(Base):
    """The big table: pharmacies times products. Kept narrow, with only two indexes."""

    __tablename__ = "pharmacy_stock"

    product_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("products.id", ondelete="CASCADE"), primary_key=True
    )
    pharmacy_id: Mapped[UUID] = mapped_column(
        ForeignKey("pharmacies.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    quantity: Mapped[int] = mapped_column()
    price_paise: Mapped[int] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StockImport(Timestamped, Base):
    __tablename__ = "stock_imports"

    pharmacy_id: Mapped[UUID] = mapped_column(
        ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ImportStatus] = mapped_column(text_enum(ImportStatus))
    file_key: Mapped[str] = mapped_column(String(200))
    rows_saved: Mapped[int] = mapped_column(default=0)
    rows_skipped: Mapped[int] = mapped_column(default=0)
    problem: Mapped[str | None] = mapped_column(String(200))


class PharmacyOrder(Timestamped, Base):
    """A patient asks one pharmacy to keep medicines aside."""

    __tablename__ = "pharmacy_orders"

    patient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pharmacy_id: Mapped[UUID] = mapped_column(
        ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[OrderStatus] = mapped_column(text_enum(OrderStatus))
    lines: Mapped[list[dict[str, str | int]]] = mapped_column(JSON)
    delivery_address: Mapped[str] = mapped_column(String(200), default="")