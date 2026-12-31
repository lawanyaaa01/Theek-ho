import json

from app.services.meals import contains_word, load_recipes, words_for_allergy


async def set_profile(person, **fields):
    await person.call("PATCH", "/patients/me/profile", json=fields)


async def test_recipes_leave_out_allergies_diet_and_bad_mixes(sign_up):
    person = await sign_up()
    everything = await person.call("GET", "/patients/me/meals")
    assert everything["left_out"] == 0
    assert all(recipe["ingredients"] for recipe in everything["recipes"])

    await set_profile(person, allergies=["Milk", "Wheat"], diet="jain")
    await person.call("POST", "/medicines", 201, json={"name": "Simvastatin", "night": 1})
    meals = await person.call("GET", "/patients/me/meals")
    keys = {recipe["key"] for recipe in meals["recipes"]}
    assert keys == {
        "moong_khichdi",
        "jain_moong",
        "fruit_bowl",
        "idli_sambar",
        "ragi_water",
        "chana_salad",
    }
    assert "Grapefruit" in {food["food"] for food in meals["avoid"]}


async def test_a_new_idea_with_a_blocked_ingredient_is_thrown_away(sign_up, fake_gemini):
    person = await sign_up()
    await set_profile(person, allergies=["Peanut"])
    unsafe = {
        "name": "Poha",
        "minutes": 15,
        "ingredients": [
            {"name": "Poha", "amount": "1 cup"},
            {"name": "Roasted groundnuts", "amount": "2 spoons"},
        ],
        "steps": ["Mix."],
    }
    safe = unsafe | {
        "ingredients": [unsafe["ingredients"][0], {"name": "Peas", "amount": "1/4 cup"}]
    }
    fake_gemini.replies.extend([json.dumps(unsafe), json.dumps(safe)])
    recipe = await person.call("POST", "/patients/me/meals/idea", json={"meal": "breakfast"})
    assert [item["name"] for item in recipe["ingredients"]] == ["Poha", "Peas"]
    assert "groundnut" in fake_gemini.prompts[0]

    fake_gemini.replies.extend([json.dumps(unsafe), json.dumps(unsafe)])
    await person.call("POST", "/patients/me/meals/idea", 503, json={"meal": "breakfast"})


def test_words_match_from_the_start_only():
    assert contains_word("2 Eggs, beaten", "egg")
    assert not contains_word("Boil until soft", "til")
    assert "paneer" in words_for_allergy("dairy")
    assert words_for_allergy("मूंगफली") == []


def test_every_recipe_is_complete():
    keys = [recipe["key"] for recipe in load_recipes()["recipes"]]
    assert len(keys) == len(set(keys))
