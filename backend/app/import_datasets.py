"""Loads the downloaded medicine lists into the database. See docs/DATASETS.md.

Put the files anywhere inside the `datasets` folder, then run `python -m app.import_datasets`.
Each run replaces the lists with what is in the folder. Patients' own data is not touched.
"""

import asyncio
import csv
from collections.abc import Iterable, Iterator
from itertools import batched
from pathlib import Path

from sqlalchemy import delete, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import close_connections, get_session_factory
from app.models import DrugName, DrugPair, Severity
from app.services import catalog
from app.services.drug_facts import catalog_ingredients, standard_name

DATASETS_DIR = Path("datasets")
CLASH_FILES = "ddinter_downloads_code_*.csv"
BATCH_SIZE = 5000
MAX_NAME_LENGTH = 120
# Worst first. The same pair can be in more than one file.
SEVERITY_ORDER = [Severity.MAJOR, Severity.MODERATE, Severity.UNKNOWN, Severity.MINOR]
# "Pantoprazole sodium" and "Pantoprazole" are the same medicine in the body.
SALT_WORDS = {
    "acetate", "anhydrous", "arginine", "besilate", "besylate", "bisulfate", "bromide", "calcium",
    "chloride", "citrate", "dihydrate", "dihydrochloride", "erbumine", "fumarate", "gluconate",
    "hemihydrate", "hydrobromide", "hydrochloride", "hydrogen", "lactate", "magnesium", "maleate",
    "mesilate", "mesylate", "monohydrate", "nitrate", "phosphate", "potassium", "sesquihydrate",
    "sodium", "succinate", "sulfate", "sulphate", "tartrate", "tosylate", "trihydrate",
}  # fmt: skip

Clashes = dict[tuple[str, str], Severity]
Names = dict[str, tuple[str, ...]]


def read_rows(path: Path, columns: list[str], delimiter: str) -> Iterator[list[str]]:
    """Finds columns by their heading, so extra or moved columns do no harm."""
    quoting = csv.QUOTE_NONE if delimiter == "\t" else csv.QUOTE_MINIMAL
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, delimiter=delimiter, quoting=quoting)
        headings = [heading.strip().lower() for heading in next(reader, [])]
        if missing := [name for name in columns if name.lower() not in headings]:
            raise SystemExit(f"{path.name} has no column called {', '.join(missing)}.")
        places = [headings.index(name.lower()) for name in columns]
        for row in reader:
            if len(row) > max(places):
                yield [row[place].strip() for place in places]


def read_clashes(paths: Iterable[Path]) -> Clashes:
    clashes: Clashes = {}
    for path in paths:
        for first, second, level in read_rows(path, ["Drug_A", "Drug_B", "Level"], ","):
            pair = tuple(sorted((standard_name(first), standard_name(second))))
            if pair[0] == pair[1] or max(map(len, pair)) > MAX_NAME_LENGTH:
                continue
            try:
                severity = Severity(level.lower())
            except ValueError:
                severity = Severity.UNKNOWN
            clashes[pair] = min(severity, clashes.get(pair, severity), key=SEVERITY_ORDER.index)
    return clashes


def remove_salt(substance: str, checked: set[str]) -> str:
    """Drops salt words only while the name is not one we know ("potassium chloride" stays)."""
    words = catalog.simplify(substance).split()
    for count in range(len(words), 0, -1):
        name = standard_name(" ".join(words[:count]))
        if name in checked:
            return name
        if words[count - 1] not in SALT_WORDS:
            return name
    return standard_name(substance)


def read_brands(brand_file: Path, checked: set[str]) -> tuple[Names, int]:
    """Brand to ingredients. A brand sold with different ingredients is left out, not guessed."""
    folder = brand_file.parent
    for name in ("ProductMaster.txt", "GenericMaster.txt", "SubstanceMaster.txt"):
        if not (folder / name).exists():
            raise SystemExit(f"{name} is missing. Unzip the whole package into one folder.")

    substances = {
        code: remove_salt(name, checked)
        for code, name in read_rows(
            folder / "SubstanceMaster.txt", ["Identifier", "Substance Name"], "\t"
        )
        if name
    }
    products = dict(read_rows(folder / "ProductMaster.txt", ["Identifier", "Product Name"], "\t"))
    generics = dict(
        read_rows(folder / "GenericMaster.txt", ["Identifier", "Substance Identifier"], "\t")
    )

    names: Names = {name: (name,) for name in substances.values()}
    found: dict[str, set[tuple[str, ...]]] = {}
    columns = ["Product Identifier", "Generic Identifier"]
    for product_code, generic_code in read_rows(brand_file, columns, "\t"):
        brand = catalog.simplify(products.get(product_code, ""))
        codes = [code.strip() for code in generics.get(generic_code, "").split("+") if code.strip()]
        if not brand or not codes or any(code not in substances for code in codes):
            continue
        found.setdefault(brand, set()).add(tuple(sorted({substances[code] for code in codes})))
    unclear = {brand for brand, choices in found.items() if len(choices) > 1}
    for brand, choices in found.items():
        if brand not in unclear and brand not in names:
            names[brand] = next(iter(choices))
    return names, len(unclear)


async def replace_lists(db: AsyncSession, names: Names, clashes: Clashes) -> None:
    """One transaction: people keep using the old lists until the new ones are complete."""
    checked = {name for pair in clashes for name in pair}
    await db.execute(delete(DrugName))
    await db.execute(delete(DrugPair))
    name_rows = (
        {
            "name": name,
            "ingredients": list(ingredients),
            "has_clash_list": all(ingredient in checked for ingredient in ingredients),
        }
        for name, ingredients in names.items()
        if len(name) <= MAX_NAME_LENGTH
    )
    for batch in batched(name_rows, BATCH_SIZE):
        await db.execute(insert(DrugName).values(batch))
    pair_rows = (
        {"first": first, "second": second, "severity": severity}
        for (first, second), severity in clashes.items()
    )
    for batch in batched(pair_rows, BATCH_SIZE):
        await db.execute(insert(DrugPair).values(batch))
    await db.commit()


def read_folder(folder: Path) -> tuple[Names, Clashes]:
    clash_files = sorted(folder.rglob(CLASH_FILES))
    brand_file = next(folder.rglob("BrandMaster.txt"), None)
    if not clash_files and brand_file is None:
        raise SystemExit(f"Nothing to load in {folder.resolve()}. See docs/DATASETS.md.")

    clashes = read_clashes(clash_files)
    print(f"Clash files: {len(clash_files)} of 8. Pairs: {len(clashes):,}.")
    checked = {name for pair in clashes for name in pair}
    names: Names = {name: (name,) for name in checked}
    if brand_file is None:
        print("No BrandMaster.txt found, so Indian brand names are not included.")
        return names, clashes

    own_ingredients = {
        ingredient for key in catalog.medicines_by_key() for ingredient in catalog_ingredients(key)
    }
    brands, unclear_count = read_brands(brand_file, checked | own_ingredients)
    print(f"Indian names: {len(brands):,}.")
    print(f"Left out, because one brand name has different ingredients: {unclear_count:,}.")
    return names | brands, clashes


async def save(names: Names, clashes: Clashes) -> None:
    async with get_session_factory()() as db:
        await replace_lists(db, names, clashes)
    await close_connections()


if __name__ == "__main__":
    print("Reading the files. This can take a few minutes.")
    asyncio.run(save(*read_folder(DATASETS_DIR)))
    print("Done. The app uses the new lists now.")