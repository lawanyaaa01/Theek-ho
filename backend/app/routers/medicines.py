"""The patient's own medicines."""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import DbSession, PatientUser
from app.schemas import Envelope, MedicineIn, MedicineOut, StockUpdate
from app.services import medicines, schedule

router = APIRouter(prefix="/medicines", tags=["medicines"])


@router.get("")
async def list_medicines(user: PatientUser, db: DbSession) -> Envelope[list[MedicineOut]]:
    rows = await medicines.list_medicines(db, user.id)
    meals = await medicines.get_meal_times(db, user.id)
    return Envelope(
        data=[medicines.to_medicine_out(row, meals) for row in rows], meta={"count": len(rows)}
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_medicine(
    request: MedicineIn, user: PatientUser, db: DbSession
) -> Envelope[MedicineOut]:
    medicine = await medicines.build_medicine(db, user.id, request)
    db.add(medicine)
    await db.commit()
    meals = await medicines.get_meal_times(db, user.id)
    return Envelope(data=medicines.to_medicine_out(medicine, meals))


@router.patch("/{medicine_id}/stock")
async def update_stock(
    medicine_id: UUID, request: StockUpdate, user: PatientUser, db: DbSession
) -> Envelope[MedicineOut]:
    medicine = await medicines.get_medicine(db, user.id, medicine_id)
    medicine.stock = request.stock
    medicine.refill_reminder_sent = False
    await db.commit()
    meals = await medicines.get_meal_times(db, user.id)
    return Envelope(data=medicines.to_medicine_out(medicine, meals))


@router.delete("/{medicine_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_medicine(medicine_id: UUID, user: PatientUser, db: DbSession) -> None:
    """The row stays for the doctor's history. It only stops showing and reminding."""
    medicine = await medicines.get_medicine(db, user.id, medicine_id)
    medicine.stopped_at = schedule.local_now()
    await db.commit()