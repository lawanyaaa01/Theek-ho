"use client";

/** What to leave out, what to be careful with, and what to cook today with its ingredients. */

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { api, messageOf } from "@/lib/api";
import type { FoodResult, Meal, Meals, Recipe } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { verdictLooks } from "@/lib/verdicts";
import { FoodArt, Steam } from "./art/food-art";
import { Button, ButtonLink, ErrorNote, Loading, SourceLink } from "./ui/basics";
import { Choices } from "./ui/choices";

const meals: { value: Meal; label: string }[] = [
  { value: "breakfast", label: "Breakfast" },
  { value: "lunch", label: "Lunch" },
  { value: "dinner", label: "Dinner" },
  { value: "snack", label: "Snack" },
];

function mealForNow(): Meal {
  const hour = new Date().getHours();
  if (hour < 11) return "breakfast";
  if (hour < 16) return "lunch";
  return hour < 19 ? "snack" : "dinner";
}

/** The painted bowl that is closest to this recipe. */
function pictureFor(recipe: Recipe): string {
  const text = [recipe.name, ...recipe.ingredients.map((item) => item.name)]
    .join(" ")
    .toLowerCase();
  const pictures = ["palak", "paneer", "egg", "chole", "dahi", "banana", "roti", "dal", "rice"];
  return pictures.find((picture) => text.includes(picture)) ?? "dal";
}

function CautionFood({ food }: { food: FoodResult }) {
  const look = verdictLooks[food.verdict];
  return (
    <li className="rounded-3xl p-4" style={{ background: look.color, color: look.text }}>
      <div className="flex items-center gap-3">
        <FoodArt food={food.key ?? ""} className="size-16 shrink-0" />
        <h3 className="flex-1 text-2xl">{food.food}</h3>
        <b>{look.label}</b>
      </div>
      {food.cautions.map((caution) => (
        <div key={caution.medicine} className="mt-2">
          <p>
            <b>{caution.medicine}: </b>
            {caution.gap ? `${caution.gap}. ` : ""}
            {caution.why}
          </p>
          <SourceLink source={caution.source} />
        </div>
      ))}
    </li>
  );
}

function RecipeCard({ recipe, isNew }: { recipe: Recipe; isNew?: boolean }) {
  const [isOpen, setIsOpen] = useState(Boolean(isNew));
  const picture = pictureFor(recipe);
  return (
    <motion.li
      layout
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.8 }}
      className={`self-start rounded-[2rem] p-5 text-ink ${isNew ? "bg-marigold" : "bg-white"}`}
    >
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        className="flex w-full items-center gap-4 text-left"
      >
        <span className="relative size-24 shrink-0">
          <Steam food={picture} />
          <FoodArt food={picture} className="size-full" />
        </span>
        <span>
          <span className="block font-display text-2xl font-extrabold leading-tight">
            {recipe.name}
          </span>
          {recipe.name_hi && <span lang="hi">{recipe.name_hi}, </span>}
          {recipe.minutes} minutes
          <span className="block font-bold underline underline-offset-4">
            {isOpen ? "Close" : "Ingredients and steps"}
          </span>
        </span>
      </button>
      {recipe.notes.map((note) => (
        <p key={note} className="mt-3 rounded-2xl bg-tangerine p-3 font-bold">
          {note}
        </p>
      ))}
      {isOpen && (
        <div className="mt-4">
          <h3 className="text-xl">Ingredients</h3>
          <ul className="mt-1 divide-y divide-ink/15">
            {recipe.ingredients.map((item) => (
              <li key={item.name} className="flex justify-between gap-3 py-1.5">
                <span>{item.name}</span>
                <b className="text-right">{item.amount}</b>
              </li>
            ))}
          </ul>
          <h3 className="mt-3 text-xl">How to make it</h3>
          <ol className="list-decimal space-y-1 pl-6">
            {recipe.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </div>
      )}
    </motion.li>
  );
}

export function MealIdeas({ patientId }: { patientId: string }) {
  const { data, error, mutate } = useApi<Meals>(`/patients/${patientId}/meals`);
  const [meal, setMeal] = useState<Meal>(mealForNow);
  const [idea, setIdea] = useState<Recipe>();
  const [isThinking, setIsThinking] = useState(false);
  const [problem, setProblem] = useState("");
  if (error) return <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />;
  if (!data) return <Loading text="Looking in the kitchen" />;

  async function askForIdea() {
    setIsThinking(true);
    setProblem("");
    try {
      setIdea(await api.post<Recipe>(`/patients/${patientId}/meals/idea`, { meal }));
    } catch (failure) {
      setProblem(messageOf(failure));
    }
    setIsThinking(false);
  }

  const leftOutFor = [
    data.diet !== "anything" && `${data.diet} food`,
    data.allergies.length > 0 && `allergy to ${data.allergies.join(", ").toLowerCase()}`,
  ].filter(Boolean);

  return (
    <div className="space-y-8">
      <section>
        <h2 className="text-4xl">
          {data.avoid.length === 0 ? "No food to avoid in our list" : "Do not eat these"}
        </h2>
        <ul className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          {data.avoid.map((food) => (
            <CautionFood key={food.food} food={food} />
          ))}
          {data.careful.map((food) => (
            <CautionFood key={food.food} food={food} />
          ))}
        </ul>
      </section>

      <section>
        <h2 className="text-4xl">You could cook</h2>
        <p className="mt-1">
          {leftOutFor.length > 0
            ? `Chosen for ${leftOutFor.join(" and ")}. We left out ${data.left_out} ${data.left_out === 1 ? "recipe" : "recipes"}.`
            : "Add your allergies and diet in Settings, and we leave those recipes out."}{" "}
          <ButtonLink href="/settings" color="plain" className="min-h-0 px-0 py-0">
            Change
          </ButtonLink>
        </p>
        {data.unchecked_allergies.length > 0 && (
          <p className="mt-2 rounded-2xl bg-hibiscus p-3 font-bold">
            We could not check {data.unchecked_allergies.join(", ")}. Please write it in English
            letters.
          </p>
        )}
        <div className="mt-4 rounded-[2rem] bg-white p-4 text-ink">
          <Choices label="For which meal?" options={meals} value={meal} onChange={setMeal} />
        </div>
        <ul className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2">
          <AnimatePresence mode="popLayout">
            {idea && <RecipeCard key={`idea-${idea.name}`} recipe={idea} isNew />}
            {data.recipes
              .filter((recipe) => recipe.meals.includes(meal))
              .map((recipe) => (
                <RecipeCard key={recipe.key} recipe={recipe} />
              ))}
          </AnimatePresence>
        </ul>
        {problem && (
          <div className="mt-4">
            <ErrorNote message={problem} />
          </div>
        )}
        <Button color="marigold" className="mt-5" disabled={isThinking} onClick={askForIdea}>
          {isThinking ? "Thinking of something new…" : "Give me a new idea"}
        </Button>
        <p className="mt-2 max-w-2xl">
          Gemini writes the new idea. We check every ingredient against your list before you see it.
          These are everyday meals, not a medical diet. If your doctor gave you food rules, for
          example for your kidneys or heart, follow those first.
        </p>
        {data.unchecked_medicines.length > 0 && (
          <p className="mt-2 font-bold">
            Not in our list, so not checked: {data.unchecked_medicines.join(", ")}.
          </p>
        )}
      </section>
    </div>
  );
}
