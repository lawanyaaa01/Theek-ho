"use client";

import { AnimatePresence, LayoutGroup, motion } from "motion/react";
import { type FormEvent, useMemo, useRef, useState } from "react";
import { FoodArt, Steam } from "@/components/art/food-art";
import { THALI_SPOTS, ThaliPlate } from "@/components/art/thali";
import { MealIdeas } from "@/components/meal-ideas";
import {
  Button,
  ButtonLink,
  ErrorNote,
  Loading,
  PageTitle,
  Room,
  SourceLink,
  Wide,
} from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import type { Food, FoodCheck, FoodResult, FoodVerdict, ThaliPhoto } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { compareVerdicts, needsCare, verdictLooks } from "@/lib/verdicts";

/** Grapefruit is here so a caution shows at once for the medicines that have one. */
const STARTING_THALI = ["roti", "dal", "palak", "dahi", "grapefruit"];
const FULL_THALI = THALI_SPOTS.length;

function BananaLeaf() {
  return (
    <svg
      viewBox="0 0 1200 520"
      preserveAspectRatio="none"
      aria-hidden
      className="absolute inset-x-0 top-0 h-[42rem] w-full"
      fill="none"
    >
      <path d="M-40 250Q300-40 760 40T1260 270Q940 540 520 500T-40 250Z" fill="#128048" />
      <path d="M-40 250Q400 210 1260 270" stroke="#d3f3de" strokeWidth="9" />
      {Array.from({ length: 15 }, (_, index) => {
        const x = 60 + index * 78;
        return (
          <path
            key={x}
            d={`M${x} 244q40-90 110-160M${x} 250q50 90 120 170`}
            stroke="#075c33"
            strokeWidth="3"
            opacity="0.45"
          />
        );
      })}
    </svg>
  );
}

function useThali(checks: Map<string, FoodResult>) {
  const [thali, setThali] = useState<string[]>(STARTING_THALI);
  const [isFull, setIsFull] = useState(false);

  function toggle(key: string) {
    const isOn = thali.includes(key);
    setIsFull(!isOn && thali.length >= FULL_THALI);
    if (isOn) setThali(thali.filter((item) => item !== key));
    else if (thali.length < FULL_THALI) setThali([...thali, key]);
  }
  function replace(keys: string[]) {
    setThali(keys.slice(0, FULL_THALI));
    setIsFull(keys.length > FULL_THALI);
  }
  const results = thali
    .map((key) => checks.get(key))
    .filter((result) => result !== undefined)
    .toSorted((a, b) => compareVerdicts(a.verdict, b.verdict));
  return { thali, isFull, toggle, replace, results };
}

function FoodOnThali({
  food,
  spot,
  result,
  onRemove,
}: {
  food: string;
  spot: (typeof THALI_SPOTS)[number];
  result: FoodResult | undefined;
  onRemove: () => void;
}) {
  const verdict = result?.verdict ?? "none_listed";
  const look = verdictLooks[verdict];
  const isFlagged = needsCare(verdict);
  return (
    <motion.button
      layoutId={`food-${food}`}
      type="button"
      onClick={onRemove}
      aria-label={`${result?.food ?? food}: ${look.label}. Take it off the thali`}
      className="absolute aspect-square -translate-x-1/2 -translate-y-1/2 rounded-full"
      style={{ left: `${spot.left}%`, top: `${spot.top}%`, width: `${spot.size}%` }}
      transition={{ type: "spring", stiffness: 170, damping: 17 }}
    >
      <Steam food={food} />
      {isFlagged && (
        <span
          className="animate-ripple absolute inset-0 rounded-full [--spread:1.45]"
          style={{ background: look.color, animationDuration: "2.4s" }}
        />
      )}
      <motion.span
        className="relative block"
        animate={isFlagged ? { rotate: [0, -7, 7, -5, 5, 0] } : { rotate: 0 }}
        transition={
          isFlagged ? { duration: 0.6, delay: 0.55, repeat: Infinity, repeatDelay: 2.6 } : {}
        }
      >
        <FoodArt food={food} className="w-full" />
      </motion.span>
      {isFlagged && (
        <span
          className="absolute -bottom-2 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full border-2 border-white px-2.5 py-0.5 text-sm font-extrabold"
          style={{ background: look.color, color: look.text }}
        >
          {look.label}
        </span>
      )}
    </motion.button>
  );
}

function OnThaliMark({ verdict = "none_listed" }: { verdict?: FoodVerdict }) {
  if (!needsCare(verdict)) {
    return (
      <span className="absolute inset-[8%] grid place-items-center rounded-full border-2 border-dashed border-leaf text-leaf">
        <Icon name="check" />
      </span>
    );
  }
  const look = verdictLooks[verdict];
  return (
    <span
      className="absolute inset-[8%] grid place-items-center rounded-full text-sm font-extrabold leading-tight"
      style={{ background: look.color, color: look.text }}
    >
      {look.label}
    </span>
  );
}

function ResultCard({ result }: { result: FoodResult }) {
  const look = verdictLooks[result.verdict];
  return (
    <motion.li
      layout
      initial={{ opacity: 0, x: 40 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 40 }}
      className="rounded-3xl p-4"
      style={{ background: look.color, color: look.text }}
    >
      <div className="flex items-center gap-3">
        <FoodArt food={result.key ?? ""} className="size-14 shrink-0" />
        <h3 className="flex-1 text-2xl">{result.food}</h3>
        <span className="font-bold">{look.label}</span>
      </div>
      {result.cautions.map((caution) => (
        <div key={caution.medicine + caution.verdict} className="mt-2">
          <p>
            <b>
              {caution.medicine}
              {caution.gap ? `: ${caution.gap}. ` : ". "}
            </b>
            {caution.why}
          </p>
          <SourceLink source={caution.source} />
        </div>
      ))}
      {result.verdict === "unknown" && (
        <p className="mt-2">We cannot say anything about this one. Ask your pharmacist.</p>
      )}
    </motion.li>
  );
}

function Kitchen({ foods, check }: { foods: Food[]; check: FoodCheck }) {
  const checks = useMemo(
    () => new Map(check.results.map((result) => [result.key ?? "", result])),
    [check],
  );
  const { thali, isFull, toggle, replace, results } = useThali(checks);
  const [typedFood, setTypedFood] = useState("");
  const [unknown, setUnknown] = useState<FoodResult[]>([]);
  const [isLooking, setIsLooking] = useState(false);
  const [problem, setProblem] = useState("");
  const photoInput = useRef<HTMLInputElement>(null);

  const quiet = results.filter((result) => result.verdict === "none_listed");
  const careCount = results.filter((result) => needsCare(result.verdict)).length;
  const headline =
    thali.length === 0
      ? "Your thali is empty"
      : careCount === 0
        ? "No listed cautions on this thali"
        : `${careCount} ${careCount === 1 ? "thing" : "things"} to watch on this thali`;

  async function lookUp(event: FormEvent) {
    event.preventDefault();
    if (!typedFood.trim()) return;
    setProblem("");
    try {
      const answer = await api.post<FoodCheck>("/food/check", { foods: [typedFood] });
      const result = answer.results[0]!;
      if (result.key === null) setUnknown([result]);
      else if (!thali.includes(result.key)) toggle(result.key);
      if (result.key !== null) setUnknown([]);
      setTypedFood("");
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  async function readPhoto(file: File | undefined) {
    if (!file) return;
    setIsLooking(true);
    setProblem("");
    try {
      const answer = await api.upload<ThaliPhoto>("/food/photo", "photo", file);
      replace(answer.found.map((food) => food.key));
      setUnknown(
        answer.not_in_list.map((food) => ({ food, key: null, verdict: "unknown", cautions: [] })),
      );
      if (answer.found.length === 0)
        setProblem("We could not spot a food we know. Tap them instead.");
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsLooking(false);
    if (photoInput.current) photoInput.current.value = "";
  }

  return (
    <LayoutGroup>
      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-[1.15fr_1fr] lg:grid-rows-[auto_1fr]">
        <div className="relative mx-auto w-full max-w-[540px]">
          <ThaliPlate className="w-full" />
          {thali.map((food, index) => (
            <FoodOnThali
              key={food}
              food={food}
              spot={THALI_SPOTS[index]!}
              result={checks.get(food)}
              onRemove={() => toggle(food)}
            />
          ))}
          {isLooking && (
            <div className="absolute inset-0 grid place-items-center rounded-full bg-white/85">
              <Loading text="Looking at your thali" />
            </div>
          )}
        </div>

        <section aria-live="polite" className="lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <h2 className="mb-4 text-4xl">{headline}</h2>
          {isFull && (
            <p className="mb-3 rounded-2xl bg-marigold p-3 font-bold text-ink">
              Your thali is full. Take something off first.
            </p>
          )}
          {problem && <ErrorNote message={problem} />}
          <ul className="mt-3 space-y-3">
            <AnimatePresence initial={false}>
              {[...unknown, ...results.filter((result) => result.verdict !== "none_listed")].map(
                (result) => (
                  <ResultCard key={result.key ?? result.food} result={result} />
                ),
              )}
              {quiet.length > 0 && (
                <motion.li key="quiet" layout className="rounded-3xl bg-white p-4 text-ink">
                  <b>No listed caution:</b> {quiet.map((result) => result.food).join(", ")}
                </motion.li>
              )}
            </AnimatePresence>
          </ul>
          <p className="mt-5">
            Checked against: {check.checked_medicines.join(", ") || "no medicines yet"}.
            {check.unchecked_medicines.length > 0 && (
              <b> Not in our list, so not checked: {check.unchecked_medicines.join(", ")}.</b>
            )}{" "}
            Our list is short. No listed caution does not mean a food is safe for you.
          </p>
        </section>
        <section className="rounded-[2rem] bg-white p-5 text-ink">
          <h2 className="text-3xl">What is on your thali?</h2>
          <p>Tap to serve it. Tap again to take it off.</p>
          <ul className="mt-4 grid grid-cols-4 gap-2 sm:grid-cols-6">
            {foods.map((food) => {
              const isOn = thali.includes(food.key);
              return (
                <li key={food.key}>
                  <button
                    type="button"
                    onClick={() => toggle(food.key)}
                    aria-pressed={isOn}
                    className={`flex w-full flex-col items-center rounded-2xl p-1.5 text-center transition ${
                      isOn ? "bg-leaf-light" : "hover:bg-leaf-light"
                    }`}
                  >
                    <span className="relative block aspect-square w-full max-w-20">
                      {isOn ? (
                        <OnThaliMark verdict={checks.get(food.key)?.verdict} />
                      ) : (
                        <motion.span layoutId={`food-${food.key}`} className="block">
                          <FoodArt food={food.key} className="w-full" />
                        </motion.span>
                      )}
                    </span>
                    <span className="mt-1 text-base font-bold leading-tight">{food.name}</span>
                    <span lang="hi" className="text-sm leading-tight">
                      {food.name_hi}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          <form onSubmit={lookUp} className="mt-5 flex gap-2">
            <label htmlFor="other-food" className="sr-only">
              Another food
            </label>
            <input
              id="other-food"
              value={typedFood}
              onChange={(event) => setTypedFood(event.target.value)}
              maxLength={80}
              placeholder="Type another food"
              className="min-h-12 min-w-0 flex-1 rounded-2xl border-2 border-ink/50 px-4 placeholder:text-ink-soft"
            />
            <Button type="submit">Check</Button>
          </form>
          <input
            ref={photoInput}
            type="file"
            accept="image/jpeg,image/png"
            className="sr-only"
            aria-label="Photo of your thali"
            tabIndex={-1}
            onChange={(event) => readPhoto(event.target.files?.[0])}
          />
          <Button
            color="marigold"
            className="mt-3 w-full"
            disabled={isLooking}
            onClick={() => photoInput.current?.click()}
          >
            <Icon name="camera" />
            Use a photo of my thali
          </Button>
          <p className="mt-2 text-base">
            Gemini names the foods in the photo. Take the food only, no faces or papers.
          </p>
        </section>
      </div>
    </LayoutGroup>
  );
}

function ThaliCheck() {
  const { data: foods, error: foodError, mutate: reloadFoods } = useApi<Food[]>("/food");
  const [check, setCheck] = useState<FoodCheck>();
  const [checkedFor, setCheckedFor] = useState<Food[]>();
  const [checkError, setCheckError] = useState("");

  if (foods && foods !== checkedFor) {
    setCheckedFor(foods);
    api
      .post<FoodCheck>("/food/check", { foods: foods.map((food) => food.key) })
      .then(setCheck)
      .catch((error) => setCheckError(messageOf(error)));
  }
  const problem = foodError ? messageOf(foodError) : checkError;

  return (
    <>
      {problem && (
        <ErrorNote
          message={problem}
          onRetry={() => {
            setCheckError("");
            setCheckedFor(undefined);
            reloadFoods();
          }}
        />
      )}
      {!check && !problem && <Loading text="Setting the thali" />}
      {foods &&
        check &&
        check.checked_medicines.length + check.unchecked_medicines.length === 0 && (
          <div className="mb-6 flex flex-wrap items-center gap-4 rounded-3xl bg-marigold p-5 text-ink">
            <p className="flex-1 basis-60 font-bold">
              Add your medicines first. Food cautions depend on what you take.
            </p>
            <ButtonLink href="/medicines">Add medicines</ButtonLink>
          </div>
        )}
      {foods && check && <Kitchen foods={foods} check={check} />}
    </>
  );
}

type Tab = "cook" | "check";
const tabs: { value: Tab; label: string }[] = [
  { value: "check", label: "Check my thali" },
  { value: "cook", label: "What can I eat?" },
];

export default function FoodPage() {
  const [tab, setTab] = useState<Tab>("check");
  return (
    <Room color="bg-leaf text-white" className="relative overflow-hidden">
      <BananaLeaf />
      <Wide className="relative">
        <PageTitle title="Food" text="Build your thali and see what your medicines say about it." />
        <div
          role="tablist"
          className="mb-7 grid max-w-xl grid-cols-2 gap-1 rounded-3xl bg-ink p-1.5"
        >
          {tabs.map((option) => (
            <button
              key={option.value}
              role="tab"
              type="button"
              aria-selected={tab === option.value}
              onClick={() => setTab(option.value)}
              className={`relative min-h-13 rounded-[1.2rem] px-2 font-bold leading-tight ${
                tab === option.value ? "text-ink" : "text-white"
              }`}
            >
              {tab === option.value && (
                <motion.span
                  layoutId="food-tab"
                  className="absolute inset-0 rounded-[1.2rem] bg-marigold"
                />
              )}
              <span className="relative">{option.label}</span>
            </button>
          ))}
        </div>
        {tab === "check" ? <ThaliCheck /> : <MealIdeas patientId="me" />}
      </Wide>
    </Room>
  );
}
