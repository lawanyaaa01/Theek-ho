"""Pydantic request and response models. Every success body is {"data": ..., "meta": {...}}."""

from datetime import date, datetime, time
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.models import (
    CheckKind,
    Diet,
    DoseStatus,
    FoodTiming,
    ImportStatus,
    OrderStatus,
    PaperStatus,
    RecordKind,
    Role,
    Slot,
    SugarMoment,
)


def reject_naive_time(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Send the time with its zone, for example 2026-12-28T11:00:00+05:30")
    return value


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
LongOptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
PhoneNumber = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^(\+?[0-9][0-9 -]{5,17})?$")
]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]
TabletCount = Annotated[int, Field(ge=0, le=6)]
ZonedTime = Annotated[datetime, AfterValidator(reject_naive_time)]


class Envelope[T](BaseModel):
    data: T
    meta: dict[str, str | int] = Field(default_factory=dict)


class RequestModel(BaseModel):
    """Unknown fields are refused, so a typo is an error and not silence."""

    model_config = ConfigDict(extra="forbid")


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# Accounts


class RegisterRequest(RequestModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=8, max_length=128)]
    full_name: ShortText
    # An admin is made on the server with `python -m app.create_admin`, never here.
    role: Literal[Role.PATIENT, Role.FAMILY, Role.STAFF, Role.DOCTOR, Role.PHARMACIST] = (
        Role.PATIENT
    )
    workplace: OptionalText = ""
    licence_number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] = ""
    claim_code: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=12)
    ] = Field(default="", description="from the slip the hospital gave a new patient")

    @model_validator(mode="after")
    def professionals_say_where_they_work(self) -> "RegisterRequest":
        is_professional = self.role in (Role.STAFF, Role.DOCTOR, Role.PHARMACIST)
        if is_professional and not (self.workplace and self.licence_number):
            raise ValueError("Add your workplace and your registration or staff number")
        return self


class LoginRequest(RequestModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]


class DemoRequest(RequestModel):
    role: Literal[Role.PATIENT, Role.DOCTOR, Role.STAFF, Role.PHARMACIST] = Role.PATIENT


class UserOut(OrmModel):
    id: UUID
    email: str | None
    full_name: str
    role: Role
    workplace: str
    is_approved: bool
    is_demo: bool


class SessionOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserOut


# Medicines and doses


class MedicineIn(RequestModel):
    name: ShortText
    strength: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] = ""
    morning: TabletCount = 0
    noon: TabletCount = 0
    night: TabletCount = 0
    food_timing: FoodTiming = FoodTiming.ANY_TIME
    starts_on: date | None = None
    ends_on: date | None = None
    stock: Annotated[int, Field(ge=0, le=2000)] | None = None

    @model_validator(mode="after")
    def dates_in_order(self) -> "MedicineIn":
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("The last day cannot be before the first day")
        return self


class StockUpdate(RequestModel):
    stock: Annotated[int, Field(ge=0, le=2000)]


class MedicineOut(OrmModel):
    id: UUID
    name: str
    strength: str
    catalog_key: str | None
    morning: int
    noon: int
    night: int
    food_timing: FoodTiming
    starts_on: date
    ends_on: date | None
    stock: int | None
    days_left: int | None = None
    used_for: str | None = None
    times: list[time] = []


class DoseAnswer(RequestModel):
    status: Literal[DoseStatus.TAKEN, DoseStatus.SKIPPED]


class DoseOut(BaseModel):
    medicine_id: UUID
    medicine_name: str
    strength: str
    tablets: int
    food_timing: FoodTiming
    due_on: date
    slot: Slot
    due_at: datetime
    status: Literal["upcoming", "due", "taken", "skipped", "no_answer"]


class DayOut(BaseModel):
    day: date
    day_number: int | None
    doses: list[DoseOut]


class GridDay(BaseModel):
    day: date
    morning: str
    noon: str
    night: str


# Food and safety


class SourceOut(BaseModel):
    name: str
    url: str


class FoodOut(BaseModel):
    key: str
    name: str
    name_hi: str


class FoodVerdict(StrEnum):
    AVOID = "avoid"
    GAP = "gap"
    LIMIT = "limit"
    STEADY = "steady"
    HELPS = "helps"
    NONE_LISTED = "none_listed"
    UNKNOWN = "unknown"


class FoodCheckRequest(RequestModel):
    foods: Annotated[list[ShortText], Field(min_length=1, max_length=20)]


class FoodCaution(BaseModel):
    medicine: str
    verdict: FoodVerdict
    why: str
    gap: str | None = None
    source: SourceOut


class FoodResult(BaseModel):
    food: str
    key: str | None
    verdict: FoodVerdict
    cautions: list[FoodCaution]


class FoodCheckOut(BaseModel):
    results: list[FoodResult]
    checked_medicines: list[str]
    unchecked_medicines: list[str]


class ThaliPhotoOut(BaseModel):
    found: list[FoodOut]
    not_in_list: list[str]


class EffectOut(BaseModel):
    label: str
    region: str
    serious: bool
    source: SourceOut


class MedicineEffects(BaseModel):
    key: str
    name: str
    used_for: str
    effects: list[EffectOut]


class PairRequest(RequestModel):
    first: ShortText
    second: ShortText


class PairOut(BaseModel):
    first: str
    second: str
    level: Literal["serious", "ask", "gap", "mild", "none_listed", "unknown"]
    why: str
    action: str
    source: SourceOut | None = None


class SymptomIn(RequestModel):
    description: LongText


class SymptomOut(OrmModel):
    id: UUID
    noted_on: date
    description: str


class SymptomMatch(BaseModel):
    medicine: str
    effect: str
    serious: bool


class SymptomSavedOut(BaseModel):
    symptom: SymptomOut
    also_listed_for: list[SymptomMatch]


# Visits


class VisitIn(RequestModel):
    title: ShortText
    place: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    starts_at: ZonedTime


class VisitUpdate(RequestModel):
    starts_at: ZonedTime | None = None
    is_done: bool | None = None


class VisitOut(BaseModel):
    id: UUID
    title: str
    place: str
    starts_at: datetime
    is_done: bool
    is_unconfirmed: bool = Field(description="the day has passed and nobody said they went")
    next_reminders: list[datetime]


# Papers


class ReadMedicine(BaseModel):
    """What Gemini copied from the paper for one medicine."""

    name: Annotated[str, Field(max_length=80)]
    strength: Annotated[str, Field(max_length=30)] = ""
    morning: TabletCount = 0
    noon: TabletCount = 0
    night: TabletCount = 0
    days: Annotated[int, Field(ge=1, le=365)] | None = None
    food_timing: FoodTiming = FoodTiming.ANY_TIME
    unclear: bool = Field(default=False, description="true if any part was hard to read")


class ReadVisit(BaseModel):
    title: Annotated[str, Field(max_length=80)]
    on: Annotated[str, Field(description="YYYY-MM-DD, or empty if not written")] = ""


class PaperReading(BaseModel):
    hospital: Annotated[str, Field(max_length=120)] = ""
    doctor_name: Annotated[str, Field(max_length=80)] = ""
    reason: Annotated[str, Field(max_length=300)] = ""
    medicines: Annotated[list[ReadMedicine], Field(max_length=20)] = []
    visits: Annotated[list[ReadVisit], Field(max_length=10)] = []
    warning_signs: Annotated[list[str], Field(max_length=12)] = []


class PaperOut(OrmModel):
    id: UUID
    status: PaperStatus
    created_at: datetime
    problem: str | None
    reason: str
    warning_signs: list[str]
    has_file: bool = False
    hospital: str
    doctor_name: str
    checked_by_staff: bool
    decision_note: str
    reading: PaperReading | None = None


class PaperConfirm(RequestModel):
    hospital: OptionalText = ""
    doctor_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    reason: LongOptionalText = ""
    medicines: Annotated[list[MedicineIn], Field(min_length=1, max_length=20)]
    visits: Annotated[list[VisitIn], Field(max_length=10)] = []
    warning_signs: Annotated[list[LongText], Field(max_length=12)] = []
    replaces: Annotated[list[UUID], Field(max_length=20)] = Field(
        default=[], description="medicines the new ones take the place of"
    )
    decision_note: LongOptionalText = Field(
        default="", description="why a doctor accepts a serious caution"
    )


class SafetyCheckRequest(RequestModel):
    medicines: Annotated[list[ShortText], Field(min_length=1, max_length=20)]
    replaces: Annotated[list[UUID], Field(max_length=20)] = []


class SafetyFlag(BaseModel):
    kind: Literal["allergy", "same_ingredient", "pair", "not_in_list"]
    level: Literal["serious", "ask", "gap", "mild", "unknown"]
    medicines: list[str]
    why: str
    action: str
    current_medicine_id: UUID | None = None
    prescribed_at: str = Field(default="", description="where the medicine already taken is from")
    source: SourceOut | None = None


class PaperSavedOut(BaseModel):
    paper: PaperOut
    flags: list[SafetyFlag]


# Prediction


class SlotPrediction(BaseModel):
    slot: Slot
    risk: Literal["low", "medium", "high"]
    noticed: Annotated[str, Field(max_length=200)]
    why_it_matters: Annotated[str, Field(max_length=200)]
    suggestion: Annotated[str, Field(max_length=200)]


class PredictionAnswer(BaseModel):
    predictions: Annotated[list[SlotPrediction], Field(max_length=3)]


class PredictionOut(BaseModel):
    made_by: Literal["gemini", "simple_rule"]
    predictions: list[SlotPrediction]


# Care circle and summary


class InviteRequest(RequestModel):
    role: Literal[Role.DOCTOR, Role.STAFF, Role.FAMILY]
    access_days: Annotated[int, Field(ge=1, le=365)] | None = Field(
        default=None, description="empty means until the patient stops it"
    )


class InviteOut(BaseModel):
    code: str
    role: Role
    access_days: int | None
    expires_at: datetime


class AcceptInviteRequest(RequestModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, max_length=12)]


class CareLinkOut(BaseModel):
    id: UUID
    role: Role
    name: str
    workplace: str
    expires_at: datetime | None


class AccessEntry(BaseModel):
    name: str
    role: str
    what: str
    viewed_at: datetime


class NewPatientRequest(RequestModel):
    full_name: ShortText
    phone: PhoneNumber = ""


class NewPatientOut(BaseModel):
    patient_id: UUID
    full_name: str
    claim_code: str
    expires_at: datetime


class PatientCard(BaseModel):
    id: UUID
    name: str
    reason: str
    doses_due: int
    doses_taken: int
    needs_attention: list[str]
    next_visit: VisitOut | None
    grid: list[GridDay]


class QuestionIn(RequestModel):
    body: LongText


class QuestionOut(OrmModel):
    id: UUID
    body: str


class NoteIn(RequestModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class NoteOut(BaseModel):
    id: UUID
    doctor_name: str
    body: str
    created_at: datetime


class MedicineTotals(BaseModel):
    medicine_id: UUID
    name: str
    strength: str
    written_as: str
    due: int
    taken: int
    skipped: int
    no_answer: int
    is_running: bool


class SummaryOut(BaseModel):
    patient_id: UUID
    patient_name: str
    reason: str
    from_day: date
    to_day: date
    grid: list[GridDay]
    medicines: list[MedicineTotals]
    pairs: list[PairOut]
    questions: list[QuestionOut]
    symptoms: list[SymptomOut]
    visits: list[VisitOut]
    notes: list[NoteOut]


# Notifications


class NotificationOut(OrmModel):
    id: UUID
    title: str
    body: str
    link: str
    created_at: datetime
    read_at: datetime | None


class PushKeys(RequestModel):
    p256dh: Annotated[str, Field(max_length=200)]
    auth: Annotated[str, Field(max_length=100)]


class PushSubscriptionIn(RequestModel):
    endpoint: Annotated[str, Field(pattern=r"^https://", max_length=1000)]
    keys: PushKeys


# Profile


class ProfileUpdate(RequestModel):
    """Only the fields that are sent are changed."""

    birth_date: date | None = None
    blood_group: Literal["", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] = ""
    allergies: Annotated[list[ShortText], Field(max_length=20)] = []
    conditions: Annotated[list[ShortText], Field(max_length=20)] = []
    diet: Diet = Diet.ANYTHING
    phone: PhoneNumber = ""
    emergency_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    emergency_phone: PhoneNumber = ""
    breakfast_at: time = time(8, 0)
    lunch_at: time = time(13, 0)
    dinner_at: time = time(21, 0)
    address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    latitude: Latitude | None = None
    longitude: Longitude | None = None


class LimitsUpdate(RequestModel):
    systolic_limit: Annotated[int, Field(ge=80, le=220)] | None = None
    diastolic_limit: Annotated[int, Field(ge=40, le=140)] | None = None
    sugar_low_limit: Annotated[int, Field(ge=50, le=150)] | None = None
    sugar_high_limit: Annotated[int, Field(ge=100, le=400)] | None = None


class ProfileOut(OrmModel):
    birth_date: date | None
    blood_group: str
    allergies: list[str]
    conditions: list[str]
    diet: Diet
    phone: str
    emergency_name: str
    emergency_phone: str
    has_emergency_card: bool
    breakfast_at: time
    lunch_at: time
    dinner_at: time
    address: str
    latitude: float | None
    longitude: float | None
    systolic_limit: int | None
    diastolic_limit: int | None
    sugar_low_limit: int | None
    sugar_high_limit: int | None


# Home checks: blood pressure, blood sugar and dressings


class ReadingIn(RequestModel):
    kind: Literal[CheckKind.BLOOD_PRESSURE, CheckKind.BLOOD_SUGAR]
    systolic: Annotated[int, Field(ge=50, le=300)] | None = None
    diastolic: Annotated[int, Field(ge=30, le=200)] | None = None
    pulse: Annotated[int, Field(ge=20, le=250)] | None = None
    sugar_mg_dl: Annotated[int, Field(ge=10, le=900)] | None = None
    sugar_moment: SugarMoment = SugarMoment.ANY_TIME
    measured_at: ZonedTime | None = None

    @model_validator(mode="after")
    def has_the_right_numbers(self) -> "ReadingIn":
        if self.kind is CheckKind.BLOOD_SUGAR:
            if self.sugar_mg_dl is None:
                raise ValueError("Type the sugar number")
        elif self.systolic is None or self.diastolic is None:
            raise ValueError("Type both blood pressure numbers")
        elif self.diastolic >= self.systolic:
            raise ValueError("The first number should be the bigger one. Please check them")
        return self


class ReadingAdvice(BaseModel):
    level: Literal["ok", "watch", "high", "low", "urgent"]
    title: str
    action: str
    source: SourceOut | None = None


class ReadingOut(BaseModel):
    id: UUID
    kind: CheckKind
    measured_at: datetime
    systolic: int | None
    diastolic: int | None
    pulse: int | None
    sugar_mg_dl: int | None
    sugar_moment: SugarMoment | None
    advice: ReadingAdvice


class Insight(BaseModel):
    """The same three parts everywhere: what we noticed, why it matters, what to try."""

    noticed: str
    why_it_matters: str
    suggestion: str


class CareTaskIn(RequestModel):
    kind: CheckKind
    title: ShortText
    instructions: LongOptionalText = ""
    every_days: Annotated[int, Field(ge=1, le=60)] = 1
    starts_on: date | None = None
    ends_on: date | None = None


class CareTaskOut(BaseModel):
    id: UUID
    kind: CheckKind
    title: str
    instructions: str
    every_days: int
    ends_on: date | None
    last_done_at: datetime | None
    next_due_on: date | None
    is_due: bool
    days_late: int


class DressingOut(BaseModel):
    id: UUID
    task_id: UUID
    changed_at: datetime
    pain: int
    signs: list[str]
    note: str
    has_photo: bool


class SignOut(BaseModel):
    key: str
    label: str


class HomeChecksOut(BaseModel):
    tasks: list[CareTaskOut]
    readings: list[ReadingOut]
    dressings: list[DressingOut]
    insights: list[Insight]
    wound_signs: list[SignOut]


class DressingSavedOut(BaseModel):
    dressing: DressingOut
    advice: ReadingAdvice | None


# Health passport


class RecordOut(OrmModel):
    id: UUID
    kind: RecordKind
    title: str
    hospital: str
    taken_on: date
    content_type: str


class PassportMedicine(BaseModel):
    id: UUID
    name: str
    strength: str
    written_as: str
    food_timing: FoodTiming
    tablets_a_day: int
    amount_a_day: str = Field(description="for example 1000 mg, or empty if it cannot be added up")
    since: date
    until: date | None
    is_current: bool
    hospital: str
    doctor_name: str
    checked_by_staff: bool
    doses_due: int
    doses_taken: int


class PassportPaper(BaseModel):
    id: UUID
    created_at: datetime
    status: PaperStatus
    hospital: str
    doctor_name: str
    reason: str
    has_file: bool
    decision_note: str


class PassportOut(BaseModel):
    patient_id: UUID
    patient_name: str
    profile: ProfileOut
    hospitals: list[str]
    medicines: list[PassportMedicine]
    flags: list[SafetyFlag]
    papers: list[PassportPaper]
    records: list[RecordOut]
    latest_readings: list[ReadingOut]


class EmergencyLinkOut(BaseModel):
    token: str | None


class EmergencyCardOut(BaseModel):
    """The least a stranger needs to help in an emergency. No address, no papers."""

    name: str
    age: int | None
    blood_group: str
    allergies: list[str]
    conditions: list[str]
    medicines: list[str]
    emergency_name: str
    emergency_phone: str


# Meals


class IngredientOut(BaseModel):
    name: str
    amount: str


class RecipeOut(BaseModel):
    key: str
    name: str
    name_hi: str
    meals: list[Literal["breakfast", "lunch", "dinner", "snack"]]
    minutes: int
    ingredients: list[IngredientOut]
    steps: list[str]
    notes: list[str] = []


class MealsOut(BaseModel):
    avoid: list[FoodResult]
    careful: list[FoodResult]
    allergies: list[str]
    unchecked_allergies: list[str]
    diet: Diet
    recipes: list[RecipeOut]
    left_out: int
    checked_medicines: list[str]
    unchecked_medicines: list[str]


class MealIdeaRequest(RequestModel):
    meal: Literal["breakfast", "lunch", "dinner", "snack"]


class RecipeIdea(BaseModel):
    """What Gemini sends back. Every ingredient is checked before anyone sees it."""

    name: Annotated[str, Field(max_length=80)]
    minutes: Annotated[int, Field(ge=1, le=180)]
    ingredients: Annotated[list[IngredientOut], Field(min_length=2, max_length=15)]
    steps: Annotated[list[str], Field(min_length=1, max_length=8)]


# Pharmacies


class PharmacySearch(RequestModel):
    medicine_ids: Annotated[list[UUID], Field(max_length=20)] = Field(
        default=[], description="empty means every medicine the patient takes now"
    )
    days: Annotated[int, Field(ge=1, le=90)] = 30


class NeededMedicine(BaseModel):
    medicine_id: UUID
    name: str
    strength: str
    tablets: int


class ShelfItem(BaseModel):
    medicine_id: UUID
    wanted: str
    found: str | None
    is_same_brand: bool
    quantity: int
    status: Literal["in_stock", "few_left", "not_found"]
    price_paise: int | None
    updated_at: datetime | None


class PharmacyMatch(BaseModel):
    id: UUID
    name: str
    address: str
    phone: str
    latitude: float
    longitude: float
    distance_metres: int
    is_open_now: bool
    opens_at: time
    closes_at: time
    delivers: bool
    has_everything: bool
    items: list[ShelfItem]
    total_paise: int | None


class PharmacySearchOut(BaseModel):
    needed: list[NeededMedicine]
    searched_km: int
    pharmacies: list[PharmacyMatch]


class AreaOut(BaseModel):
    latitude: float
    longitude: float


class OrderRequest(RequestModel):
    medicine_ids: Annotated[list[UUID], Field(min_length=1, max_length=20)]
    days: Annotated[int, Field(ge=1, le=90)] = 30
    wants_delivery: bool = False


class OrderOut(BaseModel):
    id: UUID
    status: OrderStatus
    created_at: datetime
    patient_name: str
    pharmacy_name: str
    pharmacy_phone: str
    lines: list[NeededMedicine]
    delivery_address: str


class OrderAnswer(RequestModel):
    status: Literal[OrderStatus.READY, OrderStatus.NOT_AVAILABLE]


class PharmacyIn(RequestModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    phone: Annotated[PhoneNumber, Field(min_length=6)]
    pin_code: Annotated[str, Field(pattern=r"^[1-9][0-9]{5}$")]
    latitude: Latitude
    longitude: Longitude
    opens_at: time = time(9, 0)
    closes_at: time = time(22, 0)
    delivers: bool = False


class PharmacyOut(OrmModel):
    id: UUID
    name: str
    address: str
    phone: str
    pin_code: str
    latitude: float
    longitude: float
    opens_at: time
    closes_at: time
    delivers: bool


class StockLine(RequestModel):
    name: ShortText
    strength: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] = ""
    quantity: Annotated[int, Field(ge=0, le=1_000_000)]
    price_rupees: Annotated[float, Field(ge=0, le=1_000_000)]


class StockPush(RequestModel):
    lines: Annotated[list[StockLine], Field(min_length=1, max_length=5000)]


class StockItemOut(BaseModel):
    name: str
    strength: str
    quantity: int
    price_paise: int
    updated_at: datetime


class StockImportOut(OrmModel):
    id: UUID
    status: ImportStatus
    created_at: datetime
    rows_saved: int
    rows_skipped: int
    problem: str | None


class ApiKeyOut(BaseModel):
    api_key: str


# Admin


class WaitingAccount(OrmModel):
    id: UUID
    full_name: str
    email: str | None
    role: Role
    workplace: str
    licence_number: str
    created_at: datetime
