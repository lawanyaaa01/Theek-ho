"""Side effects, mixing medicines, and writing down how you feel."""

from fastapi import APIRouter, status

from app.dependencies import CurrentUser, DbSession, PatientUser
from app.models import Symptom
from app.schemas import (
    Envelope,
    MedicineEffects,
    PairOut,
    PairRequest,
    SymptomIn,
    SymptomOut,
    SymptomSavedOut,
)
from app.services import catalog, medicines, schedule, summary
from app.services.drug_facts import look_up

router = APIRouter(prefix="/safety", tags=["safety"])


@router.get("/effects")
async def list_effects(user: PatientUser, db: DbSession) -> Envelope[list[MedicineEffects]]:
    current = await medicines.current_medicines(db, user.id)
    keys = dict.fromkeys(m.catalog_key for m in current if m.catalog_key)
    return Envelope(data=[catalog.get_effects(key) for key in keys])


@router.get("/medicine-names")
async def list_medicine_names(_: CurrentUser) -> Envelope[list[str]]:
    return Envelope(data=[m["name"] for m in catalog.medicines_by_key().values()])


@router.get("/pairs")
async def list_my_pairs(user: PatientUser, db: DbSession) -> Envelope[list[PairOut]]:
    current = await medicines.current_medicines(db, user.id)
    return Envelope(
        data=await summary.cautions_between(db, [medicine.name for medicine in current])
    )


@router.post("/pairs/check")
async def check_pair(request: PairRequest, _: CurrentUser, db: DbSession) -> Envelope[PairOut]:
    facts = await look_up(db, [request.first, request.second])
    return Envelope(data=facts.check_pair(request.first, request.second))


@router.get("/symptoms")
async def list_symptoms(user: PatientUser, db: DbSession) -> Envelope[list[SymptomOut]]:
    return Envelope(data=await summary.list_symptoms(db, user.id))


@router.post("/symptoms", status_code=status.HTTP_201_CREATED)
async def add_symptom(
    request: SymptomIn, user: PatientUser, db: DbSession
) -> Envelope[SymptomSavedOut]:
    symptom = Symptom(
        patient_id=user.id,
        noted_on=schedule.local_now().date(),
        description=request.description,
    )
    db.add(symptom)
    await db.commit()
    current = await medicines.current_medicines(db, user.id)
    keys = [m.catalog_key for m in current if m.catalog_key]
    saved = SymptomSavedOut(
        symptom=SymptomOut.model_validate(symptom),
        also_listed_for=catalog.match_symptom(request.description, keys),
    )
    return Envelope(data=saved)