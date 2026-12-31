"""The patient's appointments and tests."""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import DbSession, PatientUser
from app.models import Visit
from app.schemas import Envelope, VisitIn, VisitOut, VisitUpdate
from app.services import schedule, visits

router = APIRouter(prefix="/visits", tags=["visits"])


@router.get("")
async def list_visits(user: PatientUser, db: DbSession) -> Envelope[list[VisitOut]]:
    return Envelope(data=await visits.list_visits(db, user.id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_visit(request: VisitIn, user: PatientUser, db: DbSession) -> Envelope[VisitOut]:
    visit = Visit(patient_id=user.id, **request.model_dump())
    db.add(visit)
    await db.commit()
    return Envelope(data=visits.to_visit_out(visit, schedule.local_now()))


@router.patch("/{visit_id}")
async def update_visit(
    visit_id: UUID, request: VisitUpdate, user: PatientUser, db: DbSession
) -> Envelope[VisitOut]:
    visit = await visits.get_own_visit(db, user.id, visit_id)
    if request.starts_at is not None:
        visits.move_visit(visit, request.starts_at)
    if request.is_done is not None:
        visit.is_done = request.is_done
    await db.commit()
    return Envelope(data=visits.to_visit_out(visit, schedule.local_now()))


@router.delete("/{visit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_visit(visit_id: UUID, user: PatientUser, db: DbSession) -> None:
    await db.delete(await visits.get_own_visit(db, user.id, visit_id))
    await db.commit()
