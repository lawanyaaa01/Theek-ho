"""Shared FastAPI dependencies: who is calling, and what they are allowed to do."""

from collections.abc import Callable
from typing import Annotated, NamedTuple

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.errors import NotAllowed, NotAuthenticated
from app.models import User
from app.permissions import Permission, has_permission
from app.services import care
from app.services.cache import check_rate_limit
from app.services.security import read_access_token

DbSession = Annotated[AsyncSession, Depends(get_db)]
bearer_scheme = HTTPBearer(auto_error=False)


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise NotAuthenticated("Please sign in.")
    user = await db.get(User, read_access_token(credentials.credentials))
    if user is None:
        raise NotAuthenticated("Please sign in again.")
    await check_rate_limit("user", str(user.id), limit=240, seconds=60)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def check_permission(user: User, permission: Permission) -> None:
    if not has_permission(user.role, permission):
        raise NotAllowed("Your account cannot do that.")
    if not user.is_approved:
        raise NotAllowed("Your account is waiting for approval.")


def allow(permission: Permission) -> Callable[[User], User]:
    """Least privilege: each endpoint names the one permission it needs."""

    def find_user(user: CurrentUser) -> User:
        check_permission(user, permission)
        return user

    return find_user


class PatientAccess(NamedTuple):
    """The person asking, and the patient they are allowed to work with."""

    user: User
    patient: User


def allow_for_patient(permission: Permission) -> Callable[..., PatientAccess]:
    """For paths with {patient_id}. A patient may write "me"."""

    async def find_patient(patient_id: str, user: CurrentUser, db: DbSession) -> PatientAccess:
        check_permission(user, permission)
        return PatientAccess(user, await care.find_patient(db, user, patient_id))

    return find_patient


PatientUser = Annotated[User, Depends(allow(Permission.USE_PATIENT_PAGES))]
CarerUser = Annotated[User, Depends(allow(Permission.SEE_PATIENT_LIST))]
RegistrarUser = Annotated[User, Depends(allow(Permission.REGISTER_PATIENT))]
PharmacistUser = Annotated[User, Depends(allow(Permission.MANAGE_PHARMACY))]
AdminUser = Annotated[User, Depends(allow(Permission.APPROVE_ACCOUNTS))]

ViewPatient = Annotated[PatientAccess, Depends(allow_for_patient(Permission.VIEW_PATIENT))]
EditProfile = Annotated[PatientAccess, Depends(allow_for_patient(Permission.EDIT_PROFILE))]
AddPaper = Annotated[PatientAccess, Depends(allow_for_patient(Permission.ADD_PAPER))]
AddRecord = Annotated[PatientAccess, Depends(allow_for_patient(Permission.ADD_RECORD))]
AddReading = Annotated[PatientAccess, Depends(allow_for_patient(Permission.ADD_READING))]
PlanCare = Annotated[PatientAccess, Depends(allow_for_patient(Permission.PLAN_CARE))]
WriteNote = Annotated[PatientAccess, Depends(allow_for_patient(Permission.WRITE_NOTE))]
SetLimits = Annotated[PatientAccess, Depends(allow_for_patient(Permission.SET_LIMITS))]
