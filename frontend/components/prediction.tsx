"use client";

/** What may be missed next: what we noticed, why it matters, and one thing to try. */

import { motion } from "motion/react";
import { slotNames } from "@/lib/format";
import type { Prediction, Slot } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { SlotIcon } from "./ui/icons";

const RISK_LEVEL = { low: 0, medium: 1, high: 2 };
const riskWords = {
  low: "will probably go fine",
  medium: "might slip",
  high: "is likely to slip",
};

function RiskDial({ risk }: { risk: keyof typeof RISK_LEVEL }) {
  const angle = [-62, 0, 62][RISK_LEVEL[risk]];
  return (
    <svg viewBox="0 0 160 96" className="w-40 shrink-0" aria-hidden fill="none" strokeWidth="20">
      <path d="M20 84A60 60 0 0 1 48 33" stroke="#35b56a" />
      <path d="M52 30A60 60 0 0 1 108 30" stroke="#ffb91d" />
      <path d="M112 33A60 60 0 0 1 140 84" stroke="#ff7a2f" />
      <motion.g
        initial={{ rotate: -80 }}
        animate={{ rotate: angle }}
        transition={{ type: "spring", stiffness: 60, damping: 7, delay: 0.3 }}
        style={{ originX: 0.5, originY: 1 }}
      >
        <path d="M80 84V40" stroke="#fff" strokeWidth="7" strokeLinecap="round" />
      </motion.g>
      <circle cx="80" cy="84" r="9" fill="#fff" />
    </svg>
  );
}

export function PredictionPanel({ slots }: { slots: Slot[] }) {
  const { data } = useApi<Prediction>("/doses/prediction");
  const upcoming = data?.predictions.filter((item) => slots.includes(item.slot)) ?? [];
  const riskiest = upcoming.toSorted((a, b) => RISK_LEVEL[b.risk] - RISK_LEVEL[a.risk])[0];
  if (!data || !riskiest) return null;

  return (
    <section className="rounded-[2rem] bg-jamun p-6 text-white">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <RiskDial risk={riskiest.risk} />
        <h2 className="flex-1 basis-52 text-3xl">
          <SlotIcon slot={riskiest.slot} className="mr-2 inline-block size-9" />
          {slotNames[riskiest.slot]} {riskWords[riskiest.risk]}
        </h2>
      </div>
      <dl className="mt-4 space-y-2">
        <div>
          <dt className="font-bold text-marigold">What we noticed</dt>
          <dd>{riskiest.noticed}</dd>
        </div>
        <div>
          <dt className="font-bold text-marigold">Why it matters</dt>
          <dd>{riskiest.why_it_matters}</dd>
        </div>
        <div>
          <dt className="font-bold text-marigold">Try this</dt>
          <dd>{riskiest.suggestion}</dd>
        </div>
      </dl>
      <p className="mt-4 text-base text-white/85">
        {data.made_by === "gemini"
          ? "A guess by Gemini from your counts only. It can be wrong."
          : "A simple estimate from your last 14 days. It can be wrong."}
      </p>
    </section>
  );
}
