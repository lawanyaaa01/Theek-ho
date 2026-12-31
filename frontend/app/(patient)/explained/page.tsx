"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { ButtonLink, ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { SlotIcon } from "@/components/ui/icons";
import { messageOf } from "@/lib/api";
import { type Language, languageNames, words } from "@/lib/explained-words";
import { writtenAs } from "@/lib/format";
import type { Paper, Medicine, Slot } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const SLOTS: Slot[] = ["morning", "noon", "night"];
const ANSWERS = [0, 1, 2, 3];

function MedicineExplained({ medicine, language }: { medicine: Medicine; language: Language }) {
  const [answer, setAnswer] = useState<number | null>(null);
  const text = words[language];
  const isWhenNeeded = SLOTS.every((slot) => medicine[slot] === 0);

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.5fr_1fr]">
      <section className="rounded-[2rem] bg-white p-6">
        <h2 className="text-3xl">{text.paperSays}</h2>
        <p className="mt-3 border-4 border-dashed border-ink/40 p-4 font-mono text-xl font-bold sm:text-2xl">
          Tab {medicine.name} {medicine.strength} {writtenAs(medicine)}
        </p>
        <h2 className="mt-6 text-3xl">{text.itMeans}</h2>
        {isWhenNeeded ? (
          <p className="mt-2 text-xl">{text.whenNeeded}</p>
        ) : (
          <div className="mt-3 grid grid-cols-3 gap-3">
            {SLOTS.map((slot, index) => (
              <motion.div
                key={medicine.id + slot}
                initial={{ y: 50, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ delay: index * 0.15, type: "spring", stiffness: 180, damping: 13 }}
                className={`flex flex-col items-center rounded-3xl p-4 text-center ${
                  medicine[slot] > 0 ? "bg-marigold" : "bg-ink/8"
                }`}
              >
                <b className="font-display text-5xl font-extrabold leading-none">
                  {medicine[slot]}
                </b>
                <SlotIcon slot={slot} className="my-2 size-14" />
                <b>{text[slot]}</b>
                <span>{medicine[slot] > 0 ? text.tablets(medicine[slot]) : text.none}</span>
              </motion.div>
            ))}
          </div>
        )}
        {medicine.food_timing !== "any_time" && (
          <p className="mt-4 text-xl font-bold">{text.timing[medicine.food_timing]}</p>
        )}
      </section>
      {!isWhenNeeded && (
        <section className="self-start rounded-[2rem] bg-jamun p-6 text-white">
          <h2 className="text-3xl">{text.quizTitle}</h2>
          <p className="mt-1 text-xl">{text.quiz(medicine.name)}</p>
          <div className="mt-4 grid grid-cols-4 gap-2">
            {ANSWERS.map((number) => (
              <button
                key={number}
                type="button"
                aria-pressed={answer === number}
                onClick={() => setAnswer(number)}
                className={`min-h-14 rounded-2xl font-display text-3xl font-extrabold ${
                  answer === number ? "bg-marigold text-ink" : "bg-white text-ink hover:bg-white/85"
                }`}
              >
                {number}
              </button>
            ))}
          </div>
          <AnimatePresence mode="wait">
            {answer !== null && (
              <motion.p
                key={answer}
                role="status"
                initial={{ scale: 0.8, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                className="mt-4 text-xl font-bold text-marigold"
              >
                {answer === medicine.night ? text.right : text.wrong}
              </motion.p>
            )}
          </AnimatePresence>
        </section>
      )}
    </div>
  );
}

export default function ExplainedPage() {
  const [language, setLanguage] = useState<Language>("en");
  const [chosenId, setChosenId] = useState<string | null>(null);
  const { data: medicines, error } = useApi<Medicine[]>("/medicines");
  const { data: paper } = useApi<Paper | null>("/patients/me/papers/latest");
  const chosen = medicines?.find((medicine) => medicine.id === chosenId) ?? medicines?.[0];

  return (
    <Room color="bg-marigold-light">
      <Wide>
        <PageTitle title="Your paper, explained" />
        <div role="group" aria-label="Language" className="mb-6 flex gap-2">
          {(Object.keys(languageNames) as Language[]).map((key) => (
            <button
              key={key}
              type="button"
              lang={key}
              aria-pressed={language === key}
              onClick={() => setLanguage(key)}
              className={`min-h-12 rounded-2xl px-5 text-xl font-bold ${
                language === key ? "bg-hibiscus text-white" : "bg-white hover:bg-hibiscus-light"
              }`}
            >
              {languageNames[key]}
            </button>
          ))}
        </div>
        {error && <ErrorNote message={messageOf(error)} />}
        {!medicines && !error && <Loading />}
        <div lang={language} className="space-y-5">
          {paper?.reason && (
            <section className="rounded-[2rem] bg-sky p-6">
              <h2 className="text-3xl">{words[language].why}</h2>
              <p className="text-xl" lang="en">
                {paper.reason}
              </p>
            </section>
          )}
          {chosen && medicines && (
            <>
              <div role="group" aria-label="Medicine" className="flex flex-wrap gap-2">
                {medicines.map((medicine) => (
                  <button
                    key={medicine.id}
                    type="button"
                    aria-pressed={medicine.id === chosen.id}
                    onClick={() => setChosenId(medicine.id)}
                    className={`min-h-12 rounded-2xl px-4 font-bold ${
                      medicine.id === chosen.id ? "bg-ink text-white" : "bg-white hover:bg-white/60"
                    }`}
                  >
                    {medicine.name}
                  </button>
                ))}
              </div>
              <MedicineExplained key={chosen.id} medicine={chosen} language={language} />
            </>
          )}
        </div>
        {medicines?.length === 0 && (
          <div className="rounded-[2rem] bg-white p-6">
            <p className="mb-3">Add your paper first, then we can explain it.</p>
            <ButtonLink href="/paper">Add my paper</ButtonLink>
          </div>
        )}
      </Wide>
    </Room>
  );
}
