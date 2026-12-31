"""For pharmacies: their shop, their stock, and requests from patients."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, UploadFile, status

from app.dependencies import DbSession, PharmacistUser
from app.errors import NotAuthenticated, NotFound
from app.models import Pharmacy
from app.schemas import (
    ApiKeyOut,
    Envelope,
    OrderAnswer,
    OrderOut,
    PharmacyIn,
    PharmacyOut,
    StockImportOut,
    StockItemOut,
    StockPush,
)
from app.services import pharmacies, stock, storage
from app.services.cache import check_rate_limit

router = APIRouter(prefix="/pharmacy-desk", tags=["pharmacy desk"])


async def get_pharmacy(user: PharmacistUser, db: DbSession) -> Pharmacy:
    return await stock.get_own_pharmacy(db, user.id)


async def get_pharmacy_by_key(
    db: DbSession, x_pharmacy_key: Annotated[str, Header(max_length=100)]
) -> Pharmacy:
    pharmacy = await stock.find_by_api_key(db, x_pharmacy_key)
    if pharmacy is None:
        raise NotAuthenticated("That pharmacy key does not work.")
    return pharmacy


OwnPharmacy = Annotated[Pharmacy, Depends(get_pharmacy)]
KeyPharmacy = Annotated[Pharmacy, Depends(get_pharmacy_by_key)]


@router.get("/pharmacy")
async def read_pharmacy(user: PharmacistUser, db: DbSession) -> Envelope[PharmacyOut | None]:
    try:
        pharmacy = await stock.get_own_pharmacy(db, user.id)
    except NotFound:
        return Envelope(data=None)
    return Envelope(data=PharmacyOut.model_validate(pharmacy))


@router.put("/pharmacy")
async def save_pharmacy(
    request: PharmacyIn, user: PharmacistUser, db: DbSession
) -> Envelope[PharmacyOut]:
    pharmacy = await stock.save_own_pharmacy(db, user, request)
    return Envelope(data=PharmacyOut.model_validate(pharmacy))


@router.get("/stock")
async def list_stock(
    pharmacy: OwnPharmacy, db: DbSession, search: Annotated[str, Query(max_length=80)] = ""
) -> Envelope[list[StockItemOut]]:
    return Envelope(data=await stock.list_stock(db, pharmacy.id, search.strip()))


@router.put("/stock", status_code=status.HTTP_204_NO_CONTENT)
async def save_stock(request: StockPush, pharmacy: OwnPharmacy, db: DbSession) -> None:
    """For changing a few lines by hand."""
    await stock.save_lines(db, pharmacy.id, request.lines)


@router.post("/stock/push", status_code=status.HTTP_204_NO_CONTENT)
async def push_stock(request: StockPush, pharmacy: KeyPharmacy, db: DbSession) -> None:
    """For billing software: send changed lines with the X-Pharmacy-Key header."""
    await check_rate_limit("stock-push", str(pharmacy.id), limit=60, seconds=60)
    await stock.save_lines(db, pharmacy.id, request.lines)


@router.post("/stock/file", status_code=status.HTTP_202_ACCEPTED)
async def upload_stock_file(
    file: UploadFile, pharmacy: OwnPharmacy, db: DbSession
) -> Envelope[StockImportOut]:
    content = await file.read(storage.max_upload_bytes() + 1)
    stock_import = await stock.start_import(db, pharmacy, content)
    return Envelope(data=StockImportOut.model_validate(stock_import))


@router.get("/stock/imports")
async def list_imports(pharmacy: OwnPharmacy, db: DbSession) -> Envelope[list[StockImportOut]]:
    rows = await stock.list_imports(db, pharmacy.id)
    return Envelope(data=[StockImportOut.model_validate(row) for row in rows])


@router.post("/api-key", status_code=status.HTTP_201_CREATED)
async def make_api_key(pharmacy: OwnPharmacy, db: DbSession) -> Envelope[ApiKeyOut]:
    return Envelope(data=ApiKeyOut(api_key=await stock.make_api_key(db, pharmacy)))


@router.get("/orders")
async def list_orders(pharmacy: OwnPharmacy, db: DbSession) -> Envelope[list[OrderOut]]:
    return Envelope(data=await pharmacies.list_orders(db, pharmacy_id=pharmacy.id))


@router.patch("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def answer_order(
    order_id: UUID, request: OrderAnswer, pharmacy: OwnPharmacy, db: DbSession
) -> None:
    await pharmacies.answer_order(db, pharmacy, order_id, request.status)
