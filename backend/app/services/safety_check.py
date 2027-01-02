"""Checks new medicines against everything the patient already takes, from every hospital."""

import re
from itertools import combinations
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Medicine, Paper
from app.schemas import SafetyFlag
from app.services import catalog, medicines, profiles
from app.services.drug_facts import DrugFacts, look_up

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


def find_allergy_flags(
    facts: DrugFacts, names: list[str], allergies: list[str]
) -> list[SafetyFlag]:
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
        if facts.belongs_to_allergy(name, allergy)
    ]


def find_unlisted_flags(facts: DrugFacts, names: list[str]) -> list[SafetyFlag]:
    """Says plainly what was not checked, so that no warning never looks like "safe"."""
    flags = []
    for name in names:
        medicine = facts.find(name)
        if medicine.catalog_key:
            continue
        if not medicine.ingredients:
            why = "It is not in our list, so we could not check it."
        elif medicine.has_clash_list:
            why = (
                f"It contains {' and '.join(medicine.ingredients)}. We looked for clashes, "
                "but have no food notes and did not check every allergy family."
            )
        else:
            why = (
                f"It contains {' and '.join(medicine.ingredients)}. "
                "We have no full list of clashes for it."
            )
        flags.append(
            SafetyFlag(
                kind="not_in_list",
                level="unknown",
                medicines=[name],
                why=why,
                action="Check it by hand, or ask a pharmacist.",
            )
        )
    return flags


def find_same_ingredient_flag(
    facts: DrugFacts, new_name: str, current: Medicine, hospital: str
) -> SafetyFlag | None:
    new_ingredients = facts.find(new_name).ingredients
    is_same = (
        bool(set(new_ingredients) & set(facts.find(current.name).ingredients))
        if new_ingredients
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
    facts: DrugFacts, first: str, second: str, current: Medicine | None = None, hospital: str = ""
) -> SafetyFlag | None:
    pair = facts.check_pair(first, second)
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
    everything = [*names, *profile.allergies, *(medicine.name for medicine in staying)]
    facts = await look_up(db, everything)
    flags = find_allergy_flags(facts, names, profile.allergies) + find_unlisted_flags(facts, names)
    for name in names:
        for current in staying:
            hospital = hospitals.get(current.id, "")
            flag = find_same_ingredient_flag(facts, name, current, hospital) or find_pair_flag(
                facts, name, current.name, current, hospital
            )
            if flag:
                flags.append(flag)
    for first, second in combinations(names, 2):
        if flag := find_pair_flag(facts, first, second):
            flags.append(flag)
    return sort_flags(flags)


async def check_current_medicines(db: AsyncSession, patient_id: UUID) -> list[SafetyFlag]:
    """The same checks for what the patient takes today."""
    profile = await profiles.get_profile(db, patient_id)
    hospitals = await hospitals_by_medicine(db, patient_id)
    current = await medicines.current_medicines(db, patient_id)
    names = [medicine.name for medicine in current]
    facts = await look_up(db, [*names, *profile.allergies])
    flags = find_allergy_flags(facts, names, profile.allergies) + find_unlisted_flags(facts, names)
    for first, second in combinations(current, 2):
        hospital = hospitals.get(second.id, "")
        flag = find_same_ingredient_flag(facts, first.name, second, hospital) or find_pair_flag(
            facts, first.name, second.name, second, hospital
        )
        if flag:
            flags.append(flag)
    return sort_flags(flags)