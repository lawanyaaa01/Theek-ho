import json

import pytest

from app.services import catalog
from app.services.drug_facts import DrugFacts

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


async def add(person, *names):
    for name in names:
        await person.call("POST", "/medicines", 201, json={"name": name, "morning": 1})


async def check(person, *foods):
    result = await person.call("POST", "/food/check", json={"foods": list(foods)})
    return result, {item["food"]: item["verdict"] for item in result["results"]}


async def test_food_verdicts_follow_the_medicines(sign_up):
    person = await sign_up()
    _, before = await check(person, "grapefruit")
    assert before == {"Grapefruit": "none_listed"}

    await add(person, "Amlodipine", "Iron", "Mystery Herb")
    result, verdicts = await check(person, "chakotra", "chai", "orange", "dal", "sushi")
    assert verdicts == {
        "Grapefruit": "avoid",
        "Chai": "gap",
        "Orange": "helps",
        "Dal": "none_listed",
        "sushi": "unknown",
    }
    assert result["unchecked_medicines"] == ["Mystery Herb"]
    caution = result["results"][0]["cautions"][0]
    assert caution["medicine"] == "Amlodipine"
    assert caution["source"]["url"].startswith("https://www.nhs.uk/")


async def test_the_strictest_caution_is_the_headline(sign_up):
    person = await sign_up()
    await add(person, "Metformin", "Metronidazole")
    result, verdicts = await check(person, "beer")
    assert verdicts == {"Alcohol": "avoid"}
    assert [c["medicine"] for c in result["results"][0]["cautions"]] == [
        "Metronidazole",
        "Metformin",
    ]


async def test_photo_only_names_foods(sign_up, fake_gemini):
    person = await sign_up()
    fake_gemini.replies.append(json.dumps({"foods": ["Chapati", "curd", "pizza"]}))
    photo = {"photo": ("thali.png", PNG, "image/png")}
    answer = await person.call("POST", "/food/photo", files=photo)
    assert [food["key"] for food in answer["found"]] == ["roti", "dahi"]
    assert answer["not_in_list"] == ["pizza"]


async def test_photo_without_gemini_gives_a_helpful_error(sign_up):
    person = await sign_up()
    photo = {"photo": ("thali.png", PNG, "image/png")}
    response = await person.client.post("/api/v1/food/photo", files=photo)
    assert response.status_code == 503
    assert "Tap the foods" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    ("first", "second", "level"),
    [
        ("Warf", "Brufen", "serious"),
        ("Brufen", "Warf", "serious"),
        ("Simvastatin", "Amlodipine", "ask"),
        ("Thyronorm 50", "Iron", "gap"),
        ("Dolo 650", "Crocin", "serious"),
        ("Metformin", "Paracetamol", "none_listed"),
        ("Metformin", "Unknown Tonic", "unknown"),
    ],
)
def test_pairs(first, second, level):
    assert DrugFacts().check_pair(first, second).level == level


async def test_symptom_is_saved_and_matched_without_blame(sign_up):
    person = await sign_up()
    await add(person, "Amlodipine", "Metformin")
    saved = await person.call(
        "POST", "/safety/symptoms", 201, json={"description": "Swollen ankles since yesterday"}
    )
    assert {match["medicine"] for match in saved["also_listed_for"]} == {"Amlodipine"}
    assert len(await person.call("GET", "/safety/symptoms")) == 1


def test_every_caution_has_a_source_and_known_names():
    data = catalog.load_catalog()
    foods = {food["key"] for food in data["foods"]}
    for medicine in data["medicines"]:
        for rule in medicine["foods"]:
            assert rule["food"] in foods
            assert rule["source"] in data["sources"]
            assert (rule["verdict"] == "gap") == ("gap" in rule)
    assert all(source["url"].startswith("https://") for source in data["sources"].values())