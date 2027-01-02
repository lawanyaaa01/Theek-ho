"""The downloaded lists, in the layout their publishers use. The rows are made up."""

from pathlib import Path

import pytest
from sqlalchemy import delete

from app.db import get_session_factory
from app.import_datasets import read_folder, replace_lists
from app.models import DrugName, DrugPair
from app.services.drug_facts import look_up

CLASHES = {
    "A": ["DDInter1,Metformin,DDInter9,Furosemide,Moderate"],
    "B": [
        "DDInter2,Warfarin,DDInter3,Acetaminophen,Minor",
        "DDInter2,Warfarin,DDInter4,Rosuvastatin,Moderate",
        # The same pair again, the other way round and worse. The worse one must win.
        "DDInter4,Rosuvastatin,DDInter2,Warfarin,Major",
        "DDInter2,Warfarin,DDInter5,Telmisartan,Unknown",
        "DDInter5,Telmisartan,DDInter6,Potassium chloride,Major",
    ],
}
PACKAGE = {
    "SubstanceMaster.txt": [
        "Identifier\tSubstance Name\tCAS Number",
        "301\tRosuvastatin calcium\t\t",
        "302\tTelmisartan\t\t",
        "303\tHydrochlorothiazide\t\t",
        "304\tAcetaminophen\t\t",
        "305\tPotassium chloride\t\t",
        "306\tPiperacillin sodium\t\t",
        "307\tAmlodipine besilate\t\t",
    ],
    "ProductMaster.txt": [
        "Identifier\tProduct Name",
        "501\tRosuvas\t",
        "502\tTelma  H\t",
        "503\tFevergo\t",
        "504\tMixup\t",
        "505\tPipzo",
        "506\tAmlokind\t",
        "507\tNothing Known\t",
    ],
    "GenericMaster.txt": [
        "Identifier\tGeneric Name\tSubstance Identifier\tDose Form",
        "701\tRosuvastatin 10 mg oral tablet\t301\t1\t",
        "702\tTelmisartan 40 mg and hydrochlorothiazide 12.5 mg oral tablet\t303+302\t1\t",
        "703\tAcetaminophen 500 mg oral tablet\t304\t1\t",
        "704\tPiperacillin injection\t306\t1\t",
        "705\tAmlodipine 5 mg oral tablet\t307\t1\t",
    ],
    "BrandMaster.txt": [
        "Identifier\tBrand Name\tProduct Identifier\tSupplier Identifier\tGeneric Identifier",
        "1\tRosuvas 10 mg oral tablet\t501\t901\t701",
        "2\tTelma H oral tablet\t502\t901\t702\t\tUNKNOWN",
        "3\tFevergo 500 mg oral tablet\t503\t901\t703",
        "4\tMixup oral tablet\t504\t901\t701",
        "5\tMixup cold oral tablet\t504\t901\t703",
        "6\tPipzo injection\t505\t901\t704",
        "7\tAmlokind 5 mg oral tablet\t506\t901\t705",
        "8\tNothing Known vaccine\t507\t901\t",
        "9\tshort row",
    ],
}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "ddinter").mkdir()
    for letter, rows in CLASHES.items():
        file = tmp_path / "ddinter" / f"ddinter_downloads_code_{letter}.csv"
        file.write_text("\n".join(["DDInterID_A,Drug_A,DDInterID_B,Drug_B,Level", *rows]))
    package = tmp_path / "anything" / "FlatFilePackage"
    package.mkdir(parents=True)
    for name, rows in PACKAGE.items():
        (package / name).write_text("\r\n".join(rows), encoding="utf-8-sig")
    return tmp_path


@pytest.fixture
async def lists(folder: Path):
    async with get_session_factory()() as db:
        await replace_lists(db, *read_folder(folder))
        yield db
        await db.execute(delete(DrugName))
        await db.execute(delete(DrugPair))
        await db.commit()


async def test_names_lead_to_ingredients(lists):
    names = [
        "Rosuvas 10",
        "Telma H 40",
        "Telma 40",
        "Fevergo",
        "Mixup",
        "Amlokind-5",
        "Nothing Known",
    ]
    facts = await look_up(lists, names)
    assert facts.find("Rosuvas 10").ingredients == ("rosuvastatin",)
    assert facts.find("Telma H 40").ingredients == ("hydrochlorothiazide", "telmisartan")
    assert facts.find("Telma 40").catalog_key == "telmisartan"
    assert facts.find("Telma H 40").catalog_key is None
    assert facts.find("Fevergo").catalog_key == "paracetamol"
    assert facts.find("Amlokind-5").catalog_key == "amlodipine"
    assert facts.find("Mixup").ingredients == ()
    assert facts.find("Nothing Known").ingredients == ()
    assert (await look_up(lists, ["Potassium chloride"])).find(
        "Potassium chloride"
    ).ingredients == ("potassium chloride",)


@pytest.mark.parametrize(
    ("first", "second", "level"),
    [
        ("Rosuvas 10", "Warf 5", "serious"),
        ("Warf 5", "Rosuvas 10", "serious"),
        ("Fevergo", "Dolo 650", "serious"),
        ("Telma H", "Telma", "serious"),
        ("Telma H", "Warf", "ask"),
        ("Rosuvas", "Metformin", "none_listed"),
        ("Warf", "Brufen", "serious"),
        ("Mixup", "Warf", "unknown"),
    ],
)
async def test_clashes_between_brands(lists, first, second, level):
    facts = await look_up(lists, [first, second])
    assert facts.check_pair(first, second).level == level


async def test_a_penicillin_outside_our_own_list_is_still_caught(lists):
    facts = await look_up(lists, ["Pipzo", "Penicillin", "Rosuvas", "Ampicillin"])
    assert facts.belongs_to_allergy("Pipzo", "Penicillin")
    assert facts.belongs_to_allergy("Pipzo", "Ampicillin")
    assert not facts.belongs_to_allergy("Rosuvas", "Penicillin")


async def test_a_new_paper_uses_the_lists(lists, sign_up):
    person = await sign_up()
    await person.call("POST", "/medicines", 201, json={"name": "Warf 5", "morning": 1})
    body = {"medicines": ["Rosuvas 10", "Pipzo"]}
    flags = await person.call("POST", "/patients/me/papers/check", json=body)
    serious = [flag for flag in flags if flag["level"] == "serious"]
    assert [flag["medicines"] for flag in serious] == [["Rosuvas 10", "Warf 5"]]
    assert serious[0]["source"]["name"] == "DDInter 2.0"
    notes = {flag["medicines"][0]: flag["why"] for flag in flags if flag["level"] == "unknown"}
    assert "rosuvastatin" in notes["Rosuvas 10"] and "looked for clashes" in notes["Rosuvas 10"]
    assert "no full list of clashes" in notes["Pipzo"]


async def test_loading_again_replaces_the_lists(lists, folder):
    for file in folder.rglob("*Master.txt"):
        file.unlink()
    await replace_lists(lists, *read_folder(folder))
    facts = await look_up(lists, ["Rosuvas", "Rosuvastatin"])
    assert facts.find("Rosuvas").ingredients == ()
    assert facts.find("Rosuvastatin").ingredients == ("rosuvastatin",)


def test_clear_messages_when_files_are_wrong(tmp_path, folder):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SystemExit, match="Nothing to load"):
        read_folder(empty)
    next(folder.rglob("GenericMaster.txt")).unlink()
    with pytest.raises(SystemExit, match="GenericMaster.txt is missing"):
        read_folder(folder)