"""Food, side effect and mixing cautions from data/catalog.json. No AI is used here."""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.schemas import (
    EffectOut,
    FoodCaution,
    FoodOut,
    FoodResult,
    FoodVerdict,
    MedicineEffects,
    PairOut,
    SourceOut,
    SymptomMatch,
)

CATALOG_PATH = Path(__file__).parent.parent / "data" / "catalog.json"
# The first match in this order is the headline shown for a food.
VERDICT_ORDER = [
    FoodVerdict.AVOID,
    FoodVerdict.GAP,
    FoodVerdict.LIMIT,
    FoodVerdict.STEADY,
    FoodVerdict.HELPS,
]
# Too common to link a patient's own words to a side effect.
COMMON_WORDS = {
    "and", "after", "feel", "feeling", "from", "have", "more", "often", "that", "the", "this",
    "trouble", "with", "very", "your", "being", "does", "not", "away", "for",
}  # fmt: skip


@lru_cache
def load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def simplify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


@lru_cache
def medicines_by_key() -> dict[str, dict[str, Any]]:
    return {medicine["key"]: medicine for medicine in load_catalog()["medicines"]}


@lru_cache
def medicine_names() -> dict[str, str]:
    """Every generic and brand name we know, pointing at the medicine's key."""
    names = {}
    for medicine in load_catalog()["medicines"]:
        for name in [medicine["key"].replace("_", " "), medicine["name"], *medicine["brands"]]:
            names[simplify(name)] = medicine["key"]
    return names


@lru_cache
def food_names() -> dict[str, str]:
    names = {}
    for food in load_catalog()["foods"]:
        for name in [food["key"].replace("_", " "), food["name"], *food["also_called"]]:
            names[simplify(name)] = food["key"]
    return names


def find_medicine_key(name: str) -> str | None:
    """Exact name first, then a known name at the start ("Glycomet 500 SR")."""
    wanted = simplify(name)
    names = medicine_names()
    if wanted in names:
        return names[wanted]
    matches = [known for known in names if wanted.startswith(f"{known} ")]
    return names[max(matches, key=len)] if matches else None


def find_food_key(name: str) -> str | None:
    return food_names().get(simplify(name))


def belongs_to_allergy(medicine_name: str, allergy: str) -> bool:
    """True for the medicine itself, or one from a group such as penicillins."""
    medicine_key, allergy_key = find_medicine_key(medicine_name), find_medicine_key(allergy)
    if medicine_key is None:
        return simplify(medicine_name) == simplify(allergy)
    if medicine_key == allergy_key:
        return True
    allergy_words = set(simplify(allergy).split())
    return any(
        allergy_words & set(load_catalog()["allergy_groups"][group])
        for group in medicines_by_key()[medicine_key].get("allergy_groups", [])
    )


def source(key: str) -> SourceOut:
    return SourceOut(**load_catalog()["sources"][key])


def list_foods() -> list[FoodOut]:
    return [FoodOut(**food) for food in load_catalog()["foods"]]


def check_food(food_text: str, medicine_keys: list[str]) -> FoodResult:
    food_key = find_food_key(food_text)
    if food_key is None:
        return FoodResult(food=food_text, key=None, verdict=FoodVerdict.UNKNOWN, cautions=[])

    food_name = next(f["name"] for f in load_catalog()["foods"] if f["key"] == food_key)
    cautions = [
        FoodCaution(
            medicine=medicines_by_key()[medicine_key]["name"],
            verdict=rule["verdict"],
            why=rule["why"],
            gap=rule.get("gap"),
            source=source(rule["source"]),
        )
        for medicine_key in medicine_keys
        for rule in medicines_by_key()[medicine_key]["foods"]
        if rule["food"] == food_key
    ]
    cautions.sort(key=lambda caution: VERDICT_ORDER.index(caution.verdict))
    verdict = cautions[0].verdict if cautions else FoodVerdict.NONE_LISTED
    return FoodResult(food=food_name, key=food_key, verdict=verdict, cautions=cautions)


def get_effects(medicine_key: str) -> MedicineEffects:
    medicine = medicines_by_key()[medicine_key]
    return MedicineEffects(
        key=medicine_key,
        name=medicine["name"],
        used_for=medicine["used_for"],
        effects=[
            EffectOut(
                label=effect["label"],
                region=effect["region"],
                serious=effect["serious"],
                source=source(effect["source"]),
            )
            for effect in medicine["effects"]
        ],
    )


def check_pair(first_name: str, second_name: str) -> PairOut:
    first_key, second_key = find_medicine_key(first_name), find_medicine_key(second_name)
    if first_key is None or second_key is None:
        return PairOut(
            first=first_name,
            second=second_name,
            level="unknown",
            why="At least one of these is not in our list.",
            action="Ask your pharmacist before taking them together.",
        )

    names = medicines_by_key()
    first, second = names[first_key]["name"], names[second_key]["name"]
    if first_key == second_key:
        return PairOut(
            first=first_name,
            second=second_name,
            level="serious",
            why=f"Both contain {first}. Taking both could mean a double dose.",
            action="Ask your doctor which one to take. Do not take both.",
        )

    wanted = sorted([first_key, second_key])
    for pair in load_catalog()["pairs"]:
        if pair["medicines"] == wanted:
            return PairOut(
                first=first,
                second=second,
                level=pair["level"],
                why=pair["why"],
                action=pair["action"],
                source=source(pair["source"]),
            )
    return PairOut(
        first=first,
        second=second,
        level="none_listed",
        why="Our list has no caution for this pair.",
        action="Our list is short. Ask your pharmacist if you are not sure.",
    )


def meaningful_words(text: str) -> set[str]:
    return {word for word in simplify(text).split() if len(word) > 2 and word not in COMMON_WORDS}


def match_symptom(description: str, medicine_keys: list[str]) -> list[SymptomMatch]:
    """Shared words only. This says "also listed", never "caused by"."""
    words = meaningful_words(description)
    return [
        SymptomMatch(
            medicine=medicines_by_key()[key]["name"],
            effect=effect["label"],
            serious=effect["serious"],
        )
        for key in medicine_keys
        for effect in medicines_by_key()[key]["effects"]
        if words & meaningful_words(effect["label"])
    ]
