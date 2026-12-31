"""Sign up, sign in and rotating refresh tokens."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.errors import Conflict, NotAuthenticated, NotFound
from app.models import PatientProfile, RefreshToken, Role, User, utc_now
from app.permissions import NEEDS_APPROVAL
from app.schemas import RegisterRequest
from app.services import care
from app.services.security import hash_password, hash_secret, new_secret, verify_password

# Two tabs opened together both send the same token. That is not theft.
REUSE_GRACE = timedelta(seconds=30)


async def register(db: AsyncSession, request: RegisterRequest) -> User:
    if request.claim_code:
        user = await care.use_claim_code(db, request.claim_code)
    else:
        user = User(role=request.role, is_approved=request.role not in NEEDS_APPROVAL)
        db.add(user)
    user.email = request.email.lower()
    user.password_hash = hash_password(request.password)
    user.full_name = request.full_name
    user.workplace = request.workplace
    user.licence_number = request.licence_number
    try:
        await db.flush()
        if user.role is Role.PATIENT and not request.claim_code:
            db.add(PatientProfile(patient_id=user.id))
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise Conflict("An account with this email already exists. Try signing in.") from error
    return user


async def sign_in(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email.lower()))
    if not verify_password(password, user.password_hash if user else None):
        raise NotAuthenticated("That email and password do not match.")
    return user


async def issue_refresh_token(db: AsyncSession, user_id: UUID) -> str:
    token = new_secret()
    expires_at = utc_now() + timedelta(days=get_settings().refresh_token_days)
    await db.execute(
        delete(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.expires_at < utc_now()
        )
    )
    db.add(RefreshToken(user_id=user_id, token_hash=hash_secret(token), expires_at=expires_at))
    await db.commit()
    return token


async def rotate_refresh_token(db: AsyncSession, token: str) -> tuple[User, str]:
    """Each refresh token works once. Seeing an old one again signs out every device."""
    stored = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_secret(token)).with_for_update()
    )
    if stored is None or stored.expires_at < utc_now():
        raise NotAuthenticated("Please sign in again.")
    if stored.used_at is None:
        stored.used_at = utc_now()
    elif utc_now() - stored.used_at > REUSE_GRACE:
        await sign_out_everywhere(db, stored.user_id)
        raise NotAuthenticated("Please sign in again.")

    user = await db.get_one(User, stored.user_id)
    return user, await issue_refresh_token(db, user.id)


async def sign_out_everywhere(db: AsyncSession, user_id: UUID) -> None:
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user_id))
    await db.commit()


async def sign_out(db: AsyncSession, token: str) -> None:
    await db.execute(delete(RefreshToken).where(RefreshToken.token_hash == hash_secret(token)))
    await db.commit()


async def list_waiting(db: AsyncSession) -> list[User]:
    rows = await db.scalars(
        select(User).where(User.is_approved.is_(False)).order_by(User.created_at).limit(100)
    )
    return list(rows)


async def get_waiting(db: AsyncSession, user_id: UUID) -> User:
    user = await db.get(User, user_id)
    if user is None or user.is_approved:
        raise NotFound("That account is not waiting for approval.")
    return user


async def approve(db: AsyncSession, user_id: UUID) -> None:
    user = await get_waiting(db, user_id)
    user.is_approved = True
    await db.commit()


async def turn_away(db: AsyncSession, user_id: UUID) -> None:
    await db.delete(await get_waiting(db, user_id))
    await db.commit()
