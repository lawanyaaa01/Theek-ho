"""One patient: profile, passport, home checks, records, meals, notes and appointments.

The same paths serve the patient ("me") and the people they let in.
"""

from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Form, Response, UploadFile, status

from app.dependencies import (
    AddReading,
    AddRecord,
    DbSession,
    EditProfile,
    PlanCare,
    SetLimits,
    ViewPatient,
    WriteNote,
)
from app.errors import NotFound
from app.models import DoctorNote, DressingChange, HealthRecord, RecordKind, Visit
from app.schemas import (
    CareTaskIn,
    CareTaskOut,
    DressingSavedOut,
    Envelope,
    HomeChecksOut,
    LimitsUpdate,
    MealIdeaRequest,
    MealsOut,
    NoteIn,
    NoteOut,
    PassportOut,
    ProfileOut,
    ProfileUpdate,
    ReadingIn,
    ReadingOut,
    RecipeOut,
    RecordOut,
    ShortText,
    SummaryOut,
    VisitIn,
    VisitOut,
)
from app.services import (
    care,
    fhir,
    home_checks,
    meals,
    passport,
    profiles,
    schedule,
    storage,
    summary,
    visits,
)
from app.services.cache import check_rate_limit
from app.services.notify import notify

router = APIRouter(prefix="/patients/{patient_id}", tags=["patients"])


@router.get("/profile")
async def get_profile(access: ViewPatient, db: DbSession) -> Envelope[ProfileOut]:
    profile = await profiles.get_profile(db, access.patient.id)
    return Envelope(data=profiles.to_profile_out(profile))


@router.patch("/profile")
async def update_profile(
    request: ProfileUpdate, access: EditProfile, db: DbSession
) -> Envelope[ProfileOut]:
    profile = await profiles.get_profile(db, access.patient.id)
    for field, value in request.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    await db.commit()
    return Envelope(data=profiles.to_profile_out(profile))


@router.put("/limits")
async def set_limits(
    request: LimitsUpdate, access: SetLimits, db: DbSession
) -> Envelope[ProfileOut]:
    profile = await profiles.get_profile(db, access.patient.id)
    for field, value in request.model_dump().items():
        setattr(profile, field, value)
    await db.commit()
    return Envelope(data=profiles.to_profile_out(profile))


@router.get("/passport")
async def get_passport(access: ViewPatient, db: DbSession) -> Envelope[PassportOut]:
    await care.record_view(access.user, access.patient.id, "the health passport")
    return Envelope(data=await passport.build_passport(db, access.patient))


@router.get("/passport/fhir")
async def export_passport(access: ViewPatient, db: DbSession) -> dict[str, Any]:
    """A FHIR R4 Bundle for other hospital software. The standard sets the shape, so no envelope."""
    await care.record_view(access.user, access.patient.id, "a copy of the health passport")
    return fhir.to_bundle(await passport.build_passport(db, access.patient))


@router.get("/summary")
async def get_summary(access: ViewPatient, db: DbSession) -> Envelope[SummaryOut]:
    await care.record_view(access.user, access.patient.id, "the summary")
    return Envelope(data=await summary.build_summary(db, access.patient))


@router.get("/home-checks")
async def get_home_checks(access: ViewPatient, db: DbSession) -> Envelope[HomeChecksOut]:
    return Envelope(data=await home_checks.get_home_checks(db, access.patient.id))


@router.post("/readings", status_code=status.HTTP_201_CREATED)
async def add_reading(
    request: ReadingIn, access: AddReading, db: DbSession
) -> Envelope[ReadingOut]:
    return Envelope(data=await home_checks.add_reading(db, access.patient, access.user, request))


@router.post("/care-tasks", status_code=status.HTTP_201_CREATED)
async def add_care_task(
    request: CareTaskIn, access: PlanCare, db: DbSession
) -> Envelope[CareTaskOut]:
    return Envelope(data=await home_checks.add_task(db, access.patient.id, request))


@router.delete("/care-tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def stop_care_task(task_id: UUID, access: PlanCare, db: DbSession) -> None:
    await home_checks.stop_task(db, access.patient.id, task_id)


@router.post("/dressings", status_code=status.HTTP_201_CREATED)
async def add_dressing(
    access: AddReading,
    db: DbSession,
    task_id: Annotated[UUID, Form()],
    pain: Annotated[int, Form(ge=0, le=10)],
    signs: Annotated[str, Form(max_length=200, description="keys with commas between")] = "",
    note: Annotated[str, Form(max_length=300)] = "",
    photo: UploadFile | None = None,
) -> Envelope[DressingSavedOut]:
    change = DressingChange(
        patient_id=access.patient.id,
        recorded_by=access.user.id,
        task_id=task_id,
        pain=pain,
        signs=[sign for sign in signs.split(",") if sign],
        note=note.strip(),
    )
    if photo:
        content = await photo.read(storage.max_upload_bytes() + 1)
        change.photo_type = storage.detect_content_type(content, storage.IMAGE_TYPES)
        change.photo_key = await storage.save_file(
            "wounds", access.patient.id, content, change.photo_type
        )
    dressing, advice = await home_checks.add_dressing(db, access.patient, access.user, change)
    return Envelope(data=DressingSavedOut(dressing=dressing, advice=advice))


@router.get("/dressings/{change_id}/photo")
async def get_wound_photo(change_id: UUID, access: ViewPatient, db: DbSession) -> Response:
    change = await home_checks.get_dressing(db, access.patient.id, change_id)
    if change.photo_key is None:
        raise NotFound("There is no photo for this one.")
    await care.record_view(access.user, access.patient.id, "a wound photo")
    return Response(await storage.load_file(change.photo_key), media_type=change.photo_type)


@router.post("/records", status_code=status.HTTP_201_CREATED)
async def add_record(
    access: AddRecord,
    db: DbSession,
    file: UploadFile,
    title: Annotated[ShortText, Form()],
    kind: Annotated[RecordKind, Form()],
    taken_on: Annotated[date, Form()],
    hospital: Annotated[str, Form(max_length=120)] = "",
) -> Envelope[RecordOut]:
    content = await file.read(storage.max_upload_bytes() + 1)
    content_type = storage.detect_content_type(content, set(storage.FILE_SIGNATURES))
    record = HealthRecord(
        patient_id=access.patient.id,
        uploaded_by=access.user.id,
        kind=kind,
        title=title,
        hospital=hospital.strip() or access.user.workplace,
        taken_on=taken_on,
        file_key=await storage.save_file("records", access.patient.id, content, content_type),
        content_type=content_type,
    )
    db.add(record)
    await db.commit()
    return Envelope(data=RecordOut.model_validate(record))


@router.get("/records/{record_id}/file")
async def get_record_file(record_id: UUID, access: ViewPatient, db: DbSession) -> Response:
    record = await passport.get_record(db, access.patient.id, record_id)
    await care.record_view(access.user, access.patient.id, f"the record {record.title}")
    return Response(await storage.load_file(record.file_key), media_type=record.content_type)


@router.get("/meals")
async def get_meals(access: ViewPatient, db: DbSession) -> Envelope[MealsOut]:
    return Envelope(data=await meals.get_meals(db, access.patient.id))


@router.post("/meals/idea")
async def suggest_meal(
    request: MealIdeaRequest, access: ViewPatient, db: DbSession
) -> Envelope[RecipeOut]:
    await check_rate_limit("gemini", str(access.user.id), limit=20, seconds=3600)
    return Envelope(data=await meals.suggest_recipe(db, access.patient.id, request.meal))


@router.post("/notes", status_code=status.HTTP_201_CREATED)
async def add_note(request: NoteIn, access: WriteNote, db: DbSession) -> Envelope[NoteOut]:
    note = DoctorNote(patient_id=access.patient.id, doctor_id=access.user.id, body=request.body)
    db.add(note)
    await db.flush()
    title = f"A note from {access.user.full_name}"
    await notify(db, access.patient.id, title, request.body[:300], "/summary")
    await db.commit()
    data = NoteOut(
        id=note.id,
        doctor_name=access.user.full_name,
        body=note.body,
        created_at=note.created_at,
    )
    return Envelope(data=data)


@router.post("/visits", status_code=status.HTTP_201_CREATED)
async def plan_visit(request: VisitIn, access: PlanCare, db: DbSession) -> Envelope[VisitOut]:
    visit = Visit(patient_id=access.patient.id, **request.model_dump())
    db.add(visit)
    await db.flush()
    text = f"{visit.title}, {visits.day_and_place(visit)}"
    if access.user.id != access.patient.id:
        await notify(db, access.patient.id, "New appointment", text, "/visits")
    await db.commit()
    return Envelope(data=visits.to_visit_out(visit, schedule.local_now()))
