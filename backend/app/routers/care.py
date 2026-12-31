"""Who can see whom: invites, links, the helper's patient list and the access record."""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import CarerUser, CurrentUser, DbSession, PatientUser, RegistrarUser
from app.schemas import (
    AcceptInviteRequest,
    AccessEntry,
    CareLinkOut,
    Envelope,
    InviteOut,
    InviteRequest,
    NewPatientOut,
    NewPatientRequest,
    PatientCard,
)
from app.services import care, summary
from app.services.cache import check_rate_limit

router = APIRouter(prefix="/care", tags=["care"])


@router.post("/invites", status_code=status.HTTP_201_CREATED)
async def create_invite(
    request: InviteRequest, user: PatientUser, db: DbSession
) -> Envelope[InviteOut]:
    return Envelope(data=await care.create_invite(db, user.id, request.role, request.access_days))


@router.post("/invites/accept")
async def accept_invite(
    request: AcceptInviteRequest, user: CarerUser, db: DbSession
) -> Envelope[PatientCard]:
    await check_rate_limit("invite", str(user.id), limit=10, seconds=600)
    patient = await care.accept_invite(db, user, request.code)
    return Envelope(data=await summary.build_card(db, patient))


@router.get("/links")
async def list_links(user: PatientUser, db: DbSession) -> Envelope[list[CareLinkOut]]:
    return Envelope(data=await care.list_links(db, user.id))


@router.delete("/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_link(link_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await care.remove_link(db, user.id, link_id)


@router.get("/views")
async def list_views(user: PatientUser) -> Envelope[list[AccessEntry]]:
    """Who opened this patient's data, newest first."""
    return Envelope(data=await care.list_views(user.id))


@router.get("/patients")
async def list_patients(user: CarerUser, db: DbSession) -> Envelope[list[PatientCard]]:
    patients = await care.list_patients(db, user.id)
    cards = [await summary.build_card(db, patient) for patient in patients]
    cards.sort(key=lambda card: len(card.needs_attention), reverse=True)
    return Envelope(data=cards, meta={"count": len(cards)})


@router.post("/patients", status_code=status.HTTP_201_CREATED)
async def register_patient(
    request: NewPatientRequest, user: RegistrarUser, db: DbSession
) -> Envelope[NewPatientOut]:
    """For a person without an account. The answer has the code for their slip."""
    return Envelope(data=await care.register_patient(db, user, request))
