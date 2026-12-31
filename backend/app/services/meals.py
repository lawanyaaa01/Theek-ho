"""What the patient should not eat, should be careful with, and can cook today.

Food and medicine cautions come from the catalog. Allergies and diet come from the profile.
Gemini may suggest one new recipe, but every ingredient is checked here before it is shown.
"""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ServiceUnavailable
from app.models import Diet, PatientProfile
from app.schemas import FoodResult, FoodVerdict, MealsOut, RecipeIdea, RecipeOut
from app.services import catalog, medicines, profiles
from app.services.gemini import GeminiUnavailable, ask_gemini

RECIPES_PATH = Path(__file__).parent.parent / "data" / "recipes.json"
IDEA_ATTEMPTS = 2

PROMPT = """Suggest one simple Indian home recipe for {meal}, for one person, with common
ingredients. Mild spice, little oil, easy to chew.

Do not use any of these, in any form: {blocked}.

- Name every ingredient. Never write "optional" or "to taste" ingredients that are not listed.
- For salt, write the amount as "as your doctor allows".
- At most 10 ingredients and 6 short steps, in simple English.
- Do not claim it treats, helps or is safe for any illness.
"""


@lru_cache
def load_recipes() -> dict[str, Any]:
    return json.loads(RECIPES_PATH.read_text(encoding="utf-8"))


def contains_word(text: str, word: str) -> bool:
    """Matches from the start of a word, so "egg" also finds "eggs"."""
    return re.search(rf"\b{re.escape(catalog.simplify(word))}", catalog.simplify(text)) is not None


def words_for_allergy(allergy: str) -> list[str]:
    words = load_recipes()["words"]
    spoken = catalog.simplify(allergy)
    for group, names in words["allergen_names"].items():
        if any(name in spoken.split() or name == spoken for name in names):
            return words["allergens"][group]
    return [spoken] if spoken else []


def words_for_diet(diet: Diet) -> list[str]:
    words = load_recipes()["words"]
    allergens = words["allergens"]
    meat = [*words["meat"], *allergens["fish"], *allergens["shellfish"]]
    return {
        Diet.ANYTHING: [],
        Diet.EGGETARIAN: meat,
        Diet.VEGETARIAN: [*meat, *allergens["egg"]],
        Diet.JAIN: [*meat, *allergens["egg"], *words["root_vegetables"], *words["honey"]],
        Diet.VEGAN: [*meat, *allergens["egg"], *allergens["milk"], *words["honey"]],
    }[diet]


def words_for_food(food: FoodResult) -> list[str]:
    entry = next(item for item in catalog.load_catalog()["foods"] if item["key"] == food.key)
    return [entry["name"], *entry["also_called"], food.key.replace("_", " ")]


def blocked_words(profile: PatientProfile, avoid: list[FoodResult]) -> list[str]:
    words = words_for_diet(profile.diet)
    for allergy in profile.allergies:
        words = [*words, *words_for_allergy(allergy)]
    for food in avoid:
        words = [*words, *words_for_food(food)]
    return list(dict.fromkeys(words))


def is_allowed(recipe: RecipeOut, blocked: list[str]) -> bool:
    texts = [recipe.name, *recipe.steps, *(item.name for item in recipe.ingredients)]
    return not any(contains_word(text, word) for text in texts for word in blocked)


def careful_notes(recipe: RecipeOut, careful: list[FoodResult]) -> list[str]:
    ingredients = " ; ".join(item.name for item in recipe.ingredients)
    return [
        f"{caution.medicine} and {food.food.lower()}: {caution.gap or caution.why}"
        for food in careful
        if any(contains_word(ingredients, word) for word in words_for_food(food))
        for caution in food.cautions
    ]


async def check_all_foods(
    db: AsyncSession, patient_id: UUID
) -> tuple[list[FoodResult], list[str], list[str]]:
    current = await medicines.current_medicines(db, patient_id)
    known = {medicine.catalog_key: medicine.name for medicine in current if medicine.catalog_key}
    unknown = [medicine.name for medicine in current if not medicine.catalog_key]
    results = [catalog.check_food(food.name, list(known)) for food in catalog.list_foods()]
    return results, list(known.values()), unknown


async def get_meals(db: AsyncSession, patient_id: UUID) -> MealsOut:
    profile = await profiles.get_profile(db, patient_id)
    results, checked, unchecked = await check_all_foods(db, patient_id)
    avoid = [food for food in results if food.verdict is FoodVerdict.AVOID]
    careful = [
        food
        for food in results
        if food.verdict in (FoodVerdict.GAP, FoodVerdict.LIMIT, FoodVerdict.STEADY)
    ]
    blocked = blocked_words(profile, avoid)
    everything = [RecipeOut(**recipe) for recipe in load_recipes()["recipes"]]
    allowed = [recipe for recipe in everything if is_allowed(recipe, blocked)]
    for recipe in allowed:
        recipe.notes = careful_notes(recipe, careful)
    return MealsOut(
        avoid=avoid,
        careful=careful,
        allergies=profile.allergies,
        unchecked_allergies=[a for a in profile.allergies if not words_for_allergy(a)],
        diet=profile.diet,
        recipes=allowed,
        left_out=len(everything) - len(allowed),
        checked_medicines=checked,
        unchecked_medicines=unchecked,
    )


async def suggest_recipe(db: AsyncSession, patient_id: UUID, meal: str) -> RecipeOut:
    """Gemini never sees who the patient is or what they take, only the words to leave out."""
    profile = await profiles.get_profile(db, patient_id)
    meals = await get_meals(db, patient_id)
    blocked = blocked_words(profile, meals.avoid)
    prompt = PROMPT.format(meal=meal, blocked=", ".join(blocked) or "nothing")
    try:
        for _ in range(IDEA_ATTEMPTS):
            idea = await ask_gemini(prompt, RecipeIdea)
            recipe = RecipeOut(
                key="idea",
                name_hi="",
                meals=[meal],
                **idea.model_dump(),
            )
            if is_allowed(recipe, blocked):
                recipe.notes = careful_notes(recipe, meals.careful)
                return recipe
    except GeminiUnavailable as error:
        raise ServiceUnavailable(
            "We could not make a new idea just now. The recipes below still work."
        ) from error
    raise ServiceUnavailable("The new idea had something you should not eat, so we threw it away.")
