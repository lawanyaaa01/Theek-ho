"""For the admin: check who a doctor, staff member or pharmacist is before letting them in."""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import AdminUser, DbSession
from app.schemas import Envelope, WaitingAccount
from app.services import accounts

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/accounts")
async def list_waiting(_: AdminUser, db: DbSession) -> Envelope[list[WaitingAccount]]:
    rows = await accounts.list_waiting(db)
    return Envelope(data=[WaitingAccount.model_validate(row) for row in rows])


@router.post("/accounts/{user_id}/approve", status_code=status.HTTP_204_NO_CONTENT)
async def approve(user_id: UUID, _: AdminUser, db: DbSession) -> None:
    await accounts.approve(db, user_id)


@router.delete("/accounts/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def turn_away(user_id: UUID, _: AdminUser, db: DbSession) -> None:
    await accounts.turn_away(db, user_id)
