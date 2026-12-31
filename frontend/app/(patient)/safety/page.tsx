"use client";

import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { BodyMap, REGION_NAMES } from "@/components/art/body-map";
import { MixingLab } from "@/components/mixing-lab";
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
import { formatDate } from "@/lib/format";
import { site } from "@/lib/site";
import type { BodyRegion, MedicineEffects, Pair, Symptom, SymptomSaved } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const tabs = [
  { key: "body", label: "In your body" },
  { key: "mixing", label: "Mixing medicines" },
  { key: "feeling", label: "I feel something" },
] as const;
type TabKey = (typeof tabs)[number]["key"];

function SideEffects({ medicines }: { medicines: MedicineEffects[] }) {
  const [medicineKey, setMedicineKey] = useState(medicines[0]?.key);
  const [region, setRegion] = useState<BodyRegion | null>(null);
  const medicine = medicines.find((item) => item.key === medicineKey);
  if (!medicine) {
    return (
      <div className="rounded-[2rem] bg-white p-6 text-ink">
        <h2 className="text-3xl">Add your medicines first</h2>
        <p className="my-3">Then this figure shows where their side effects are felt.</p>
        <ButtonLink href="/medicines">Add medicines</ButtonLink>
      </div>
    );
  }

  const regions = [...new Set(medicine.effects.map((effect) => effect.region))].map((name) => ({
    region: name,
    serious: medicine.effects.some((effect) => effect.region === name && effect.serious),
  }));
  const shown = medicine.effects
    .filter((effect) => region === null || effect.region === region)
    .toSorted((a, b) => Number(b.serious) - Number(a.serious));
  const sources = new Map(medicine.effects.map(({ source }) => [source.url, source]));

  return (
    <div className="grid grid-cols-1 gap-8 md:grid-cols-[minmax(0,340px)_1fr]">
      <div className="self-start rounded-[2rem] bg-hibiscus-light p-5">
        <BodyMap
          regions={regions}
          selected={region}
          onSelect={(next) => setRegion(next === region ? null : next)}
        />
      </div>
      <div>
        <div role="group" aria-label="Choose a medicine" className="flex flex-wrap gap-2">
          {medicines.map((item) => (
            <button
              key={item.key}
              type="button"
              aria-pressed={item.key === medicineKey}
              onClick={() => {
                setMedicineKey(item.key);
                setRegion(null);
              }}
              className={`min-h-12 rounded-2xl px-4 font-bold ${
                item.key === medicineKey ? "bg-marigold text-ink" : "bg-white/20 hover:bg-white/30"
              }`}
            >
              {item.name}
            </button>
          ))}
        </div>
        <h2 className="mt-6 text-4xl">
          {medicine.effects.length === 0
            ? `No checked list for ${medicine.name} yet`
            : region
              ? REGION_NAMES[region]
              : `What ${medicine.name} can cause`}
        </h2>
        <p className="mt-1">
          {medicine.effects.length === 0
            ? "Please read the leaflet in the box, or ask your pharmacist."
            : region
              ? "Tap the spot again to see everything."
              : "Not everyone gets these. Tap a spot on the body to see less."}
        </p>
        <ul className="mt-4 space-y-2">
          <AnimatePresence mode="popLayout">
            {shown.map((effect) => (
              <motion.li
                key={medicine.key + effect.label}
                layout
                initial={{ opacity: 0, x: 30 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
                className={`flex items-center gap-3 rounded-2xl p-4 ${
                  effect.serious ? "bg-ink text-white" : "bg-white text-ink"
                }`}
              >
                <span className="flex-1 font-bold">{effect.label}</span>
                <span className={effect.serious ? "font-bold text-marigold" : "text-ink-soft"}>
                  {effect.serious ? "Get help now" : "Common"}
                </span>
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
        {shown.some((effect) => effect.serious) && (
          <ButtonLink href="/help" color="marigold" className="mt-4 w-full">
            <Icon name="phone" />
            Who to call
          </ButtonLink>
        )}
        <div className="mt-4 flex flex-col gap-1">
          {[...sources.values()].map((source) => (
            <SourceLink key={source.url} source={source} />
          ))}
        </div>
      </div>
    </div>
  );
}

function FeelingLog() {
  const { data: symptoms = [], mutate } = useApi<Symptom[]>("/safety/symptoms");
  const [saved, setSaved] = useState<SymptomSaved | null>(null);
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setProblem("");
    try {
      const description = new FormData(form).get("description");
      setSaved(await api.post<SymptomSaved>("/safety/symptoms", { description }));
      form.reset();
      await mutate();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-2">
      <form onSubmit={save} className="rounded-[2rem] bg-white p-6 text-ink">
        <h2 className="text-3xl">What do you feel?</h2>
        <label htmlFor="description" className="mt-2 block">
          Write it in your own words. Your doctor will see it in your summary.
        </label>
        <textarea
          id="description"
          name="description"
          required
          maxLength={300}
          rows={3}
          placeholder="My ankles look swollen since yesterday"
          className="mt-3 w-full rounded-2xl border-2 border-ink/50 p-4 placeholder:text-ink-soft"
        />
        <Button type="submit" className="mt-2 w-full">
          Save it
        </Button>
        {problem && <ErrorNote message={problem} />}
        <p className="mt-4 font-bold text-hibiscus">
          Trouble breathing, chest pain or a swollen face? Do not type. Call {site.emergencyNumber}.
        </p>
      </form>
      <div className="space-y-4">
        {saved && (
          <motion.div
            role="status"
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="rounded-[2rem] bg-marigold p-6 text-ink"
          >
            <h3 className="text-2xl">Saved for your doctor</h3>
            {saved.also_listed_for.length > 0 ? (
              <>
                <p className="mt-1">Something like this is also listed for:</p>
                <ul className="my-2 list-disc pl-6 font-bold">
                  {saved.also_listed_for.map((match) => (
                    <li key={match.medicine + match.effect}>
                      {match.medicine}: {match.effect.toLowerCase()}
                      {match.serious && " (get help now)"}
                    </li>
                  ))}
                </ul>
                <p>
                  That does not mean the medicine caused it. Keep taking it, and call your doctor or
                  pharmacist.
                </p>
              </>
            ) : (
              <p className="mt-1">If it bothers you or gets worse, call your doctor.</p>
            )}
          </motion.div>
        )}
        <div className="rounded-[2rem] bg-white/15 p-6">
          <h3 className="text-2xl">What you noted before</h3>
          {symptoms.length === 0 && <p>Nothing yet.</p>}
          <ul className="mt-2 space-y-2">
            {symptoms.map((symptom) => (
              <li key={symptom.id}>
                <b>{formatDate(symptom.noted_on)}</b> {symptom.description}
              </li>
            ))}
          </ul>
        </div>
        <p>
          You can also report a side effect to India’s drug safety programme (PvPI), free:{" "}
          <a
            className="font-bold underline underline-offset-4"
            href={`tel:${site.sideEffectHelpline}`}
          >
            {site.sideEffectHelpline}
          </a>
          , Monday to Friday, 9:00 am to 5:30 pm.
        </p>
      </div>
    </div>
  );
}

export default function SafetyPage() {
  const [tab, setTab] = useState<TabKey>("body");
  const { data: effects, error, mutate } = useApi<MedicineEffects[]>("/safety/effects");
  const { data: pairs } = useApi<Pair[]>("/safety/pairs");
  const { data: names } = useApi<string[]>("/safety/medicine-names");

  return (
    <Room color="bg-hibiscus text-white">
      <Wide>
        <PageTitle
          title="Side effects"
          text="See what your medicines can do, and which ones do not get along."
        />
        <div role="tablist" className="mb-7 grid grid-cols-3 gap-1 rounded-3xl bg-ink p-1.5">
          {tabs.map((item) => (
            <button
              key={item.key}
              role="tab"
              type="button"
              aria-selected={tab === item.key}
              onClick={() => setTab(item.key)}
              className="relative min-h-13 rounded-[1.2rem] px-2 font-bold leading-tight"
            >
              {tab === item.key && (
                <motion.span
                  layoutId="tab"
                  className="absolute inset-0 rounded-[1.2rem] bg-marigold"
                />
              )}
              <span className={`relative ${tab === item.key ? "text-ink" : ""}`}>{item.label}</span>
            </button>
          ))}
        </div>
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!effects && !error && <Loading />}
        {tab === "body" && effects && <SideEffects medicines={effects} />}
        {tab === "mixing" && names && pairs && <MixingLab names={names} myPairs={pairs} />}
        {tab === "feeling" && <FeelingLog />}
      </Wide>
    </Room>
  );
}
