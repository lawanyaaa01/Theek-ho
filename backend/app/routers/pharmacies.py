"""For patients: the nearest pharmacy with their medicines, and asking it to keep them."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, status

from app.dependencies import CurrentUser, DbSession, PatientUser
from app.models import OrderStatus
from app.schemas import (
    AreaOut,
    Envelope,
    OrderOut,
    OrderRequest,
    PharmacySearch,
    PharmacySearchOut,
)
from app.services import pharmacies

router = APIRouter(prefix="/pharmacies", tags=["pharmacies"])


@router.post("/search")
async def search(
    request: PharmacySearch, user: PatientUser, db: DbSession
) -> Envelope[PharmacySearchOut]:
    """POST, so a list of medicines never appears in a web address or a server log."""
    return Envelope(data=await pharmacies.search(db, user, request))


@router.get("/areas/{pin_code}")
async def get_area(
    pin_code: Annotated[str, Path(pattern=r"^[1-9][0-9]{5}$")], _: CurrentUser, db: DbSession
) -> Envelope[AreaOut]:
    return Envelope(data=await pharmacies.find_area(db, pin_code))


@router.get("/orders")
async def list_orders(user: PatientUser, db: DbSession) -> Envelope[list[OrderOut]]:
    return Envelope(data=await pharmacies.list_orders(db, patient_id=user.id))


@router.post("/{pharmacy_id}/orders", status_code=status.HTTP_201_CREATED)
async def place_order(
    pharmacy_id: UUID, request: OrderRequest, user: PatientUser, db: DbSession
) -> Envelope[OrderOut]:
    return Envelope(data=await pharmacies.place_order(db, user, pharmacy_id, request))


@router.post("/orders/{order_id}/collected", status_code=status.HTTP_204_NO_CONTENT)
async def collect_order(order_id: UUID, user: PatientUser, db: DbSession) -> None:
    await pharmacies.close_order(db, user.id, order_id, OrderStatus.COLLECTED)


@router.post("/orders/{order_id}/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_order(order_id: UUID, user: PatientUser, db: DbSession) -> None:
    await pharmacies.close_order(db, user.id, order_id, OrderStatus.CANCELLED)
