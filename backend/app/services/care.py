"""Who may see whom. Every request about a patient passes through find_patient."""

import secrets
from datetime import UTC, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_collection
from app.errors import NotAllowed, NotFound
from app.models import CareInvite, CareLink, PatientProfile, Role, User, utc_now
from app.schemas import AccessEntry, CareLinkOut, InviteOut, NewPatientOut, NewPatientRequest
from app.services.security import hash_secret

# No letters or digits that look alike, because people read this code aloud.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8
INVITE_HOURS = 24
CLAIM_DAYS = 30
STAFF_ACCESS_DAYS = 30


def link_is_open() -> ColumnElement[bool]:
    return or_(CareLink.expires_at.is_(None), CareLink.expires_at > func.now())


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


async def create_invite(
    db: AsyncSession, patient_id: UUID, role: Role, access_days: int | None
) -> InviteOut:
    code = new_code()
    expires_at = utc_now() + timedelta(hours=INVITE_HOURS)
    db.add(
        CareInvite(
            patient_id=patient_id,
            role=role,
            access_days=access_days,
            code_hash=hash_secret(code),
            expires_at=expires_at,
        )
    )
    await db.commit()
    return InviteOut(code=code, role=role, access_days=access_days, expires_at=expires_at)


async def use_code(db: AsyncSession, code: str, role: Role) -> CareInvite:
    """A code works once, and only for the kind of account it was made for."""
    invite = await db.scalar(
        select(CareInvite).where(CareInvite.code_hash == hash_secret(code)).with_for_update()
    )
    if invite is None or invite.used_at is not None or invite.expires_at < utc_now():
        raise NotFound("That code does not work. Ask for a new one.")
    if invite.role is not role:
        raise NotAllowed(f"This code is for a {invite.role.value} account.")
    invite.used_at = utc_now()
    return invite


async def accept_invite(db: AsyncSession, carer: User, code: str) -> User:
    invite = await use_code(db, code, carer.role)
    await link(db, invite.patient_id, carer, invite.access_days)
    await db.commit()
    return await db.get_one(User, invite.patient_id)


async def link(db: AsyncSession, patient_id: UUID, carer: User, access_days: int | None) -> None:
    """Using a new code again replaces the old end date."""
    expires_at = utc_now() + timedelta(days=access_days) if access_days else None
    await db.execute(
        insert(CareLink)
        .values(patient_id=patient_id, carer_id=carer.id, role=carer.role, expires_at=expires_at)
        .on_conflict_do_update(
            index_elements=["patient_id", "carer_id"], set_={"expires_at": expires_at}
        )
    )


async def register_patient(
    db: AsyncSession, staff: User, request: NewPatientRequest
) -> NewPatientOut:
    """For a person without an account. The code on their slip lets them take it over later."""
    patient = User(role=Role.PATIENT, full_name=request.full_name, is_approved=True)
    db.add(patient)
    await db.flush()
    code = new_code()
    expires_at = utc_now() + timedelta(days=CLAIM_DAYS)
    db.add_all(
        [
            PatientProfile(patient_id=patient.id, phone=request.phone),
            CareInvite(
                patient_id=patient.id,
                role=Role.PATIENT,
                code_hash=hash_secret(code),
                expires_at=expires_at,
            ),
        ]
    )
    await link(db, patient.id, staff, STAFF_ACCESS_DAYS)
    await db.commit()
    return NewPatientOut(
        patient_id=patient.id, full_name=patient.full_name, claim_code=code, expires_at=expires_at
    )


async def use_claim_code(db: AsyncSession, code: str) -> User:
    invite = await use_code(db, code, Role.PATIENT)
    return await db.get_one(User, invite.patient_id)


async def list_links(db: AsyncSession, patient_id: UUID) -> list[CareLinkOut]:
    rows = await db.execute(
        select(CareLink, User)
        .join(User, User.id == CareLink.carer_id)
        .where(CareLink.patient_id == patient_id, link_is_open())
        .order_by(CareLink.created_at)
    )
    return [
        CareLinkOut(
            id=care_link.id,
            role=care_link.role,
            name=carer.full_name,
            workplace=carer.workplace,
            expires_at=care_link.expires_at,
        )
        for care_link, carer in rows
    ]


async def remove_link(db: AsyncSession, user_id: UUID, link_id: UUID) -> None:
    care_link = await db.scalar(
        select(CareLink).where(
            CareLink.id == link_id,
            or_(CareLink.patient_id == user_id, CareLink.carer_id == user_id),
        )
    )
    if care_link is None:
        raise NotFound("That person is not on your list.")
    await db.delete(care_link)
    await db.commit()


async def list_patients(db: AsyncSession, carer_id: UUID) -> list[User]:
    rows = await db.scalars(
        select(User)
        .join(CareLink, CareLink.patient_id == User.id)
        .where(CareLink.carer_id == carer_id, link_is_open())
        .order_by(User.full_name)
        .limit(100)
    )
    return list(rows)


async def find_patient(db: AsyncSession, user: User, patient_id: str) -> User:
    """A patient reaches only themselves. Everyone else needs an open link."""
    if user.role is Role.PATIENT:
        if patient_id not in ("me", str(user.id)):
            raise NotFound("That patient is not on your list.")
        return user
    try:
        wanted_id = UUID(patient_id)
    except ValueError as error:
        raise NotFound("That patient is not on your list.") from error
    patient = await db.scalar(
        select(User)
        .join(CareLink, CareLink.patient_id == User.id)
        .where(CareLink.carer_id == user.id, User.id == wanted_id, link_is_open())
    )
    if patient is None:
        raise NotFound("That patient is not on your list.")
    return patient


async def list_linked(db: AsyncSession, patient_id: UUID, *roles: Role) -> list[UUID]:
    """The helpers to tell when something about this patient needs attention."""
    rows = await db.scalars(
        select(CareLink.carer_id).where(
            CareLink.patient_id == patient_id, CareLink.role.in_(roles), link_is_open()
        )
    )
    return list(rows)


async def record_view(viewer: User | None, patient_id: UUID, what: str) -> None:
    """An append-only list the patient can read: who opened what. No viewer means a QR card."""
    if viewer and viewer.id == patient_id:
        return
    await get_collection("access_log").insert_one(
        {
            "viewer_id": str(viewer.id) if viewer else None,
            "viewer_name": viewer.full_name if viewer else "Someone with your emergency card",
            "viewer_role": viewer.role.value if viewer else "",
            "patient_id": str(patient_id),
            "what": what,
            "viewed_at": utc_now(),
        }
    )


async def list_views(patient_id: UUID) -> list[AccessEntry]:
    cursor = get_collection("access_log").find({"patient_id": str(patient_id)})
    documents = await cursor.sort("viewed_at", -1).limit(50).to_list()
    return [
        AccessEntry(
            name=document["viewer_name"],
            role=document["viewer_role"],
            what=document["what"],
            viewed_at=document["viewed_at"].replace(tzinfo=UTC),
        )
        for document in documents
    ]
