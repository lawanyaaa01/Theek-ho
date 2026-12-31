"""Each patient's profile: allergies, meal times, home, and the emergency card."""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound
from app.models import PatientProfile, User
from app.schemas import EmergencyCardOut, ProfileOut
from app.services import medicines, schedule
from app.services.security import new_secret


async def get_profile(db: AsyncSession, patient_id: UUID) -> PatientProfile:
    """Every patient gets a profile when the account is made."""
    return await db.get_one(PatientProfile, patient_id)


def to_profile_out(profile: PatientProfile) -> ProfileOut:
    fields = {
        name: getattr(profile, name)
        for name in ProfileOut.model_fields
        if name != "has_emergency_card"
    }
    return ProfileOut(**fields, has_emergency_card=profile.emergency_token is not None)


def age_on(birth_date: date | None, today: date) -> int | None:
    if birth_date is None:
        return None
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1)


async def turn_on_emergency_card(db: AsyncSession, patient_id: UUID) -> str:
    """A new secret link each time, so an old printed card can be cancelled."""
    profile = await get_profile(db, patient_id)
    profile.emergency_token = new_secret()
    await db.commit()
    return profile.emergency_token


async def turn_off_emergency_card(db: AsyncSession, patient_id: UUID) -> None:
    profile = await get_profile(db, patient_id)
    profile.emergency_token = None
    await db.commit()


async def open_emergency_card(db: AsyncSession, token: str) -> tuple[UUID, EmergencyCardOut]:
    row = (
        await db.execute(
            select(PatientProfile, User.full_name)
            .join(User, User.id == PatientProfile.patient_id)
            .where(PatientProfile.emergency_token == token)
        )
    ).one_or_none()
    if row is None:
        raise NotFound("This emergency card is switched off.")
    profile, full_name = row
    current = await medicines.current_medicines(db, profile.patient_id)
    card = EmergencyCardOut(
        name=full_name,
        age=age_on(profile.birth_date, schedule.local_now().date()),
        blood_group=profile.blood_group,
        allergies=profile.allergies,
        conditions=profile.conditions,
        medicines=[
            f"{medicine.name} {medicine.strength}, {schedule.written_as(medicine)}"
            for medicine in current
        ],
        emergency_name=profile.emergency_name,
        emergency_phone=profile.emergency_phone,
    )
    return profile.patient_id, card
