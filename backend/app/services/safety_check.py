"""Checks new medicines against everything the patient already takes, from every hospital."""

import re
from itertools import combinations
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Medicine, Paper
from app.schemas import SafetyFlag
from app.services import catalog, medicines, profiles

LEVEL_ORDER = ["serious", "ask", "gap", "unknown", "mild"]
AMOUNT = re.compile(r"^(\d+(?:\.\d+)?)\s*(mg|mcg|g)$", re.IGNORECASE)


def amount_a_day(strength: str, tablets_a_day: int) -> str:
    """ "500 mg" twice a day is "1000 mg". Mixed strengths like 5/325 are left empty."""
    match = AMOUNT.match(strength.strip())
    if match is None or tablets_a_day == 0:
        return ""
    return f"{float(match[1]) * tablets_a_day:g} {match[2].lower()}"


async def hospitals_by_medicine(db: AsyncSession, patient_id: UUID) -> dict[UUID, str]:
    rows = await db.execute(
        select(Medicine.id, Paper.hospital)
        .join(Paper, Paper.id == Medicine.paper_id)
        .where(Medicine.patient_id == patient_id)
    )
    return {medicine_id: hospital for medicine_id, hospital in rows}


def find_allergy_flags(names: list[str], allergies: list[str]) -> list[SafetyFlag]:
    return [
        SafetyFlag(
            kind="allergy",
            level="serious",
            medicines=[name],
            why=f"The patient's allergy list says {allergy}.",
            action="Do not give it until a doctor has checked the allergy.",
        )
        for name in names
        for allergy in allergies
        if catalog.belongs_to_allergy(name, allergy)
    ]


def find_unlisted_flags(names: list[str]) -> list[SafetyFlag]:
    return [
        SafetyFlag(
            kind="not_in_list",
            level="unknown",
            medicines=[name],
            why="It is not in our list, so we could not check it.",
            action="Check it by hand, or ask a pharmacist.",
        )
        for name in names
        if catalog.find_medicine_key(name) is None
    ]


def find_same_ingredient_flag(new_name: str, current: Medicine, hospital: str) -> SafetyFlag | None:
    new_key = catalog.find_medicine_key(new_name)
    is_same = (
        new_key == current.catalog_key
        if new_key
        else catalog.simplify(new_name) == catalog.simplify(current.name)
    )
    if not is_same:
        return None
    where = f" from {hospital}" if hospital else ""
    return SafetyFlag(
        kind="same_ingredient",
        level="serious",
        medicines=[new_name, current.name],
        why=(
            f"The patient already takes {current.name} {current.strength}{where}. "
            "Taking both could mean a double dose."
        ),
        action="Say whether the new one takes its place, or let a doctor decide.",
        current_medicine_id=current.id,
        prescribed_at=hospital,
    )


def find_pair_flag(
    first: str, second: str, current: Medicine | None = None, hospital: str = ""
) -> SafetyFlag | None:
    pair = catalog.check_pair(first, second)
    if pair.level in ("none_listed", "unknown"):
        return None
    return SafetyFlag(
        kind="pair",
        level=pair.level,
        medicines=[first, second],
        why=pair.why,
        action=pair.action,
        current_medicine_id=current.id if current else None,
        prescribed_at=hospital,
        source=pair.source,
    )


def sort_flags(flags: list[SafetyFlag]) -> list[SafetyFlag]:
    return sorted(flags, key=lambda flag: LEVEL_ORDER.index(flag.level))


async def check_new_medicines(
    db: AsyncSession, patient_id: UUID, names: list[str], replaces: list[UUID]
) -> list[SafetyFlag]:
    profile = await profiles.get_profile(db, patient_id)
    hospitals = await hospitals_by_medicine(db, patient_id)
    staying = [
        medicine
        for medicine in await medicines.current_medicines(db, patient_id)
        if medicine.id not in replaces
    ]
    flags = find_allergy_flags(names, profile.allergies) + find_unlisted_flags(names)
    for name in names:
        for current in staying:
            hospital = hospitals.get(current.id, "")
            flag = find_same_ingredient_flag(name, current, hospital) or find_pair_flag(
                name, current.name, current, hospital
            )
            if flag:
                flags.append(flag)
    for first, second in combinations(names, 2):
        if flag := find_pair_flag(first, second):
            flags.append(flag)
    return sort_flags(flags)


async def check_current_medicines(db: AsyncSession, patient_id: UUID) -> list[SafetyFlag]:
    """The same checks for what the patient takes today."""
    profile = await profiles.get_profile(db, patient_id)
    hospitals = await hospitals_by_medicine(db, patient_id)
    current = await medicines.current_medicines(db, patient_id)
    names = [medicine.name for medicine in current]
    flags = find_allergy_flags(names, profile.allergies) + find_unlisted_flags(names)
    for first, second in combinations(current, 2):
        hospital = hospitals.get(second.id, "")
        flag = find_same_ingredient_flag(first.name, second, hospital) or find_pair_flag(
            first.name, second.name, second, hospital
        )
        if flag:
            flags.append(flag)
    return sort_flags(flags)
