"""The emergency card. The only patient data that opens without signing in."""

from typing import Annotated

from fastapi import APIRouter, Path, Request, status

from app.dependencies import DbSession, PatientUser, client_address
from app.schemas import EmergencyCardOut, EmergencyLinkOut, Envelope
from app.services import care, profiles
from app.services.cache import check_rate_limit

router = APIRouter(prefix="/emergency-card", tags=["emergency card"])


@router.get("")
async def get_link(user: PatientUser, db: DbSession) -> Envelope[EmergencyLinkOut]:
    profile = await profiles.get_profile(db, user.id)
    return Envelope(data=EmergencyLinkOut(token=profile.emergency_token))


@router.post("", status_code=status.HTTP_201_CREATED)
async def turn_on(user: PatientUser, db: DbSession) -> Envelope[EmergencyLinkOut]:
    token = await profiles.turn_on_emergency_card(db, user.id)
    return Envelope(data=EmergencyLinkOut(token=token))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def turn_off(user: PatientUser, db: DbSession) -> None:
    await profiles.turn_off_emergency_card(db, user.id)


@router.get("/{token}")
async def open_card(
    token: Annotated[str, Path(min_length=20, max_length=100)], request: Request, db: DbSession
) -> Envelope[EmergencyCardOut]:
    """For whoever scans the QR code. Each opening is written in the patient's access list."""
    await check_rate_limit("emergency", client_address(request), limit=20, seconds=60)
    patient_id, card = await profiles.open_emergency_card(db, token)
    await care.record_view(None, patient_id, "the emergency card")
    return Envelope(data=card)
