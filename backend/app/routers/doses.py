"""Today's doses and the answers to them."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import DbSession, PatientUser
from app.models import DoseStatus, Slot
from app.schemas import DayOut, DoseAnswer, Envelope, GridDay, PredictionOut
from app.services import medicines, predictions, schedule

router = APIRouter(prefix="/doses", tags=["doses"])


@router.get("")
async def get_day(user: PatientUser, db: DbSession, day: date | None = None) -> Envelope[DayOut]:
    chosen_day = day or schedule.local_now().date()
    return Envelope(data=await medicines.get_day(db, user.id, chosen_day))


@router.get("/history")
async def get_history(
    user: PatientUser, db: DbSession, days: Annotated[int, Query(ge=1, le=60)] = 14
) -> Envelope[list[GridDay]]:
    return Envelope(data=await medicines.get_history(db, user.id, days))


@router.get("/prediction")
async def get_prediction(user: PatientUser, db: DbSession) -> Envelope[PredictionOut]:
    return Envelope(data=await predictions.predict_next_doses(db, user.id))


@router.put("/{medicine_id}/{due_on}/{slot}")
async def answer_dose(
    medicine_id: UUID,
    due_on: date,
    slot: Slot,
    request: DoseAnswer,
    user: PatientUser,
    db: DbSession,
) -> Envelope[DayOut]:
    await medicines.answer_dose(db, user.id, medicine_id, due_on, slot, request.status)
    return Envelope(data=await medicines.get_day(db, user.id, due_on))


@router.delete("/{medicine_id}/{due_on}/{slot}")
async def undo_answer(
    medicine_id: UUID, due_on: date, slot: Slot, user: PatientUser, db: DbSession
) -> Envelope[DayOut]:
    await medicines.answer_dose(db, user.id, medicine_id, due_on, slot, DoseStatus.WAITING)
    return Envelope(data=await medicines.get_day(db, user.id, due_on))
