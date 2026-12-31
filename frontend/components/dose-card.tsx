"use client";

/** One dose. Tapping the tablet pops it out of the foil and marks it as taken. */

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { timingNames } from "@/lib/format";
import type { Dose } from "@/lib/types";
import { Button } from "./ui/basics";
import { Icon } from "./ui/icons";

const tabletColors = ["#d61f5c", "#5a2a9c", "#ff7a2f", "#0c7c45", "#2d6cdf"];

export function colorFor(name: string): string {
  const total = [...name].reduce((sum, letter) => sum + letter.charCodeAt(0), 0);
  return tabletColors[total % tabletColors.length]!;
}

function FoilPocket({ isTaken, color }: { isTaken: boolean; color: string }) {
  return (
    <span className="relative grid size-20 shrink-0 place-items-center rounded-2xl bg-[#c9d2da]">
      <svg viewBox="0 0 80 80" className="absolute inset-0" aria-hidden fill="none">
        <path
          d="M0 20L20 0M0 44L44 0M0 68L68 0M12 80L80 12M36 80L80 36M60 80L80 60"
          stroke="#dfe6eb"
          strokeWidth="3"
        />
        <circle
          cx="40"
          cy="40"
          r="28"
          fill={isTaken ? "#8b98a5" : "#eef3f6"}
          stroke="#8b98a5"
          strokeWidth="2"
        />
        {isTaken && (
          <path
            d="M22 30l10 6 2-12 9 9 8-9 1 13 9-2-7 11 7 9-12-1-3 11-8-9-11 6 3-12-10-4 10-5Z"
            fill="#5f6c78"
          />
        )}
      </svg>
      <AnimatePresence initial={false}>
        {!isTaken && (
          <motion.span
            key="tablet"
            className="relative"
            initial={{ scale: 0.4, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ y: -130, x: 40, rotate: 280, scale: 1.5, opacity: 0 }}
            transition={{ duration: 0.6, ease: "easeOut" }}
          >
            <svg viewBox="0 0 50 50" className="size-11" aria-hidden>
              <circle cx="25" cy="25" r="22" fill={color} />
              <path d="M10 25H40" stroke="#fff" strokeWidth="3" opacity="0.7" />
              <path
                d="M12 17q5-7 12-8"
                stroke="#fff"
                strokeWidth="4"
                strokeLinecap="round"
                opacity="0.7"
              />
            </svg>
          </motion.span>
        )}
      </AnimatePresence>
    </span>
  );
}

interface DoseCardProps {
  dose: Dose;
  onAnswer: (dose: Dose, status: "taken" | "skipped" | null) => Promise<void>;
}

export function DoseCard({ dose, onAnswer }: DoseCardProps) {
  const [isSaving, setIsSaving] = useState(false);
  const isAnswered = dose.status === "taken" || dose.status === "skipped";
  const isTaken = dose.status === "taken";

  async function answer(status: "taken" | "skipped" | null) {
    setIsSaving(true);
    await onAnswer(dose, status);
    setIsSaving(false);
  }

  return (
    <li className="rounded-3xl bg-white p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <FoilPocket isTaken={isTaken} color={colorFor(dose.medicine_name)} />
        <div className="min-w-24 flex-1">
          <h3 className="text-2xl">
            {dose.medicine_name} <span className="whitespace-nowrap">{dose.strength}</span>
          </h3>
          <p>
            {dose.tablets} {dose.tablets === 1 ? "tablet" : "tablets"}
            {dose.food_timing !== "any_time" && `, ${timingNames[dose.food_timing].toLowerCase()}`}
          </p>
          {isAnswered && (
            <p className={`font-bold ${isTaken ? "text-leaf" : "text-hibiscus"}`}>
              {isTaken ? "Taken" : "Skipped"}
            </p>
          )}
        </div>
        {isAnswered && (
          <Button color="plain" disabled={isSaving} onClick={() => answer(null)}>
            Undo
          </Button>
        )}
      </div>
      {!isAnswered && dose.status !== "upcoming" && (
        <div className="mt-4 grid grid-cols-[2fr_1fr] gap-2">
          <Button color="leaf" disabled={isSaving} onClick={() => answer("taken")}>
            <Icon name="check" />
            {dose.status === "no_answer" ? "Yes, I took it" : "Taken"}
          </Button>
          <Button color="quiet" disabled={isSaving} onClick={() => answer("skipped")}>
            {dose.status === "no_answer" ? "No" : "Skip"}
          </Button>
        </div>
      )}
      {(dose.status === "skipped" || dose.status === "no_answer") && (
        <p className="mt-3">
          Do not take extra to make up for it. Follow your paper, or ask your pharmacist.
        </p>
      )}
    </li>
  );
}
