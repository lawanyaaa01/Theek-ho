"""What is inside a medicine, and which ingredients clash. No AI is used here.

Two sources: our own small catalog, and the big downloaded lists (docs/DATASETS.md).
The catalog has more detail. The lists know far more names. The longest matching name wins, so
"Telma H" is not taken for plain "Telma".
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import product

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DrugName, DrugPair, Severity
from app.schemas import PairOut, SourceOut
from app.services import catalog

CLASH_SOURCE = SourceOut(name="DDInter 2.0", url="https://ddinter2.scbdd.com/")
# Worst first.
LEVELS = ["serious", "ask", "gap", "mild"]
LEVEL_BY_SEVERITY = {
    Severity.MAJOR: "serious",
    Severity.MODERATE: "ask",
    Severity.UNKNOWN: "ask",
    Severity.MINOR: "mild",
}
ACTIONS = {
    "serious": "Do not combine them unless your doctor has said it is OK.",
    "ask": "Ask your doctor or pharmacist before taking them together.",
    "mild": "Usually fine. Tell your doctor if you feel different.",
}
# Catalog medicines whose key is not simply the ingredient.
CATALOG_INGREDIENTS = {"co_amoxiclav": ("amoxicillin", "clavulanic acid")}
# The lists use international names. Indian papers often use the other one.
SAME_INGREDIENT = {
    "acetaminophen": "paracetamol",
    "acetylsalicylic acid": "aspirin",
    "albuterol": "salbutamol",
    "amoxycillin": "amoxicillin",
    "clavulanate": "clavulanic acid",
    "epinephrine": "adrenaline",
    "frusemide": "furosemide",
    "glyburide": "glibenclamide",
    "lignocaine": "lidocaine",
    "rifampin": "rifampicin",
    "thyroxine": "levothyroxine",
}


@dataclass(frozen=True)
class KnownMedicine:
    ingredients: tuple[str, ...] = ()
    catalog_keys: tuple[str, ...] = ()
    has_clash_list: bool = False

    @property
    def catalog_key(self) -> str | None:
        """Food and side effect notes fit only when the catalog covers the whole medicine."""
        is_whole = len(self.catalog_keys) == 1 and (
            len(self.ingredients) == 1 or self.catalog_keys[0] in CATALOG_INGREDIENTS
        )
        return self.catalog_keys[0] if is_whole else None


def catalog_ingredients(key: str) -> tuple[str, ...]:
    return CATALOG_INGREDIENTS.get(key, (key.replace("_", " "),))


def standard_name(ingredient: str) -> str:
    """One spelling per ingredient, so "Acetaminophen" and "Paracetamol" meet."""
    simple = catalog.simplify(ingredient)
    simple = SAME_INGREDIENT.get(simple, simple)
    key = catalog.medicine_names().get(simple)
    return simple if key is None or key in CATALOG_INGREDIENTS else key.replace("_", " ")


def name_starts(name: str) -> list[str]:
    """ "Telma H 40" gives "telma h 40", "telma h" and "telma"."""
    words = catalog.simplify(name).split()
    return [" ".join(words[:count]) for count in range(len(words), 0, -1)]


def find_known_name(name: str, known_names: Iterable[str]) -> str | None:
    known_names = set(known_names)
    return next((start for start in name_starts(name) if start in known_names), None)


@dataclass(frozen=True)
class DrugFacts:
    """Everything the lists say about the few names one request is about."""

    listed: dict[str, DrugName] = field(default_factory=dict)
    clashes: dict[tuple[str, str], Severity] = field(default_factory=dict)

    def find(self, name: str) -> KnownMedicine:
        own_name = find_known_name(name, catalog.medicine_names())
        listed_name = find_known_name(name, self.listed)
        if own_name and len(own_name) >= len(listed_name or ""):
            key = catalog.medicine_names()[own_name]
            return KnownMedicine(catalog_ingredients(key), (key,), has_clash_list=True)
        if listed_name is None:
            return KnownMedicine()
        row = self.listed[listed_name]
        keys = (catalog.medicine_names().get(ingredient) for ingredient in row.ingredients)
        return KnownMedicine(
            tuple(row.ingredients), tuple(key for key in keys if key), row.has_clash_list
        )

    def belongs_to_allergy(self, medicine_name: str, allergy: str) -> bool:
        """True for the ingredient itself, or one from a family such as penicillins."""
        medicine = self.find(medicine_name)
        if not medicine.ingredients:
            return catalog.simplify(medicine_name) == catalog.simplify(allergy)
        if set(medicine.ingredients) & set(self.find(allergy).ingredients):
            return True
        families = {
            family
            for key in medicine.catalog_keys
            for family in catalog.medicines_by_key()[key].get("allergy_groups", [])
        }
        if any(ingredient.endswith("cillin") for ingredient in medicine.ingredients):
            families.add("penicillins")
        allergy_words = set(catalog.simplify(allergy).split())
        if any(word.endswith("cillin") for word in allergy_words):
            allergy_words.add("penicillin")
        groups = catalog.load_catalog()["allergy_groups"]
        return any(allergy_words & set(groups[family]) for family in families)

    def check_pair(self, first_name: str, second_name: str) -> PairOut:
        """The worst thing either source says about any two ingredients."""
        first, second = self.find(first_name), self.find(second_name)
        if not first.ingredients or not second.ingredients:
            return PairOut(
                first=first_name,
                second=second_name,
                level="unknown",
                why="At least one of these is not in our list.",
                action="Ask your pharmacist before taking them together.",
            )
        shared = [name for name in first.ingredients if name in second.ingredients]
        if shared:
            return PairOut(
                first=first_name,
                second=second_name,
                level="serious",
                why=f"Both contain {' and '.join(shared)}. Taking both could mean a double dose.",
                action="Ask your doctor which one to take. Do not take both.",
            )

        found = [
            pair
            for keys in product(first.catalog_keys, second.catalog_keys)
            if (pair := catalog.find_pair(*keys))
        ]
        for ingredients in product(first.ingredients, second.ingredients):
            severity = self.clashes.get((min(ingredients), max(ingredients)))
            if severity:
                level = LEVEL_BY_SEVERITY[severity]
                found.append(
                    PairOut(
                        first=first_name,
                        second=second_name,
                        level=level,
                        why=(
                            f"{' and '.join(ingredients)} are listed as affecting each other "
                            f"(how serious: {severity.value})."
                        ).capitalize(),
                        action=ACTIONS[level],
                        source=CLASH_SOURCE,
                    )
                )
        if found:
            return min(found, key=lambda pair: LEVELS.index(pair.level))
        return PairOut(
            first=first_name,
            second=second_name,
            level="none_listed",
            why="Our list has no caution for this pair.",
            action="Our list does not cover every pair. Ask your pharmacist if you are not sure.",
        )


async def look_up(db: AsyncSession, names: Iterable[str]) -> DrugFacts:
    """Reads only the rows these names need."""
    names = list(names)
    starts = {start for name in names for start in name_starts(name)}
    if not starts:
        return DrugFacts()
    rows = await db.scalars(select(DrugName).where(DrugName.name.in_(starts)))
    facts = DrugFacts(listed={row.name: row for row in rows})
    ingredients = {item for name in names for item in facts.find(name).ingredients}
    pairs = await db.scalars(
        select(DrugPair).where(DrugPair.first.in_(ingredients), DrugPair.second.in_(ingredients))
    )
    return DrugFacts(facts.listed, {(pair.first, pair.second): pair.severity for pair in pairs})