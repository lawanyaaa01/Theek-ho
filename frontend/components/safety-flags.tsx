"use client";

/** Cautions between medicines, from every hospital the patient has been to. */

import { AnimatePresence, motion } from "motion/react";
import type { SafetyFlag } from "@/lib/types";
import { Button, SourceLink } from "./ui/basics";

const looks: Record<SafetyFlag["level"], { label: string; className: string }> = {
  serious: { label: "Stop and check", className: "bg-hibiscus text-white" },
  ask: { label: "Ask first", className: "bg-tangerine text-ink" },
  gap: { label: "Leave a gap", className: "bg-marigold text-ink" },
  unknown: { label: "Check by hand", className: "bg-jamun-light text-ink" },
  mild: { label: "Usually fine", className: "bg-leaf-light text-ink" },
};

interface SafetyFlagsProps {
  flags: SafetyFlag[];
  onReplace?: (medicineId: string) => void;
}

export function SafetyFlags({ flags, onReplace }: SafetyFlagsProps) {
  return (
    <ul className="space-y-3">
      <AnimatePresence initial={false}>
        {flags.map((flag) => {
          const look = looks[flag.level];
          const canReplace =
            onReplace && flag.kind === "same_ingredient" && flag.current_medicine_id;
          return (
            <motion.li
              key={flag.kind + flag.medicines.join() + flag.why}
              layout
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 40 }}
              className={`rounded-3xl p-4 ${look.className}`}
            >
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <h3 className="text-2xl">{flag.medicines.join(" + ")}</h3>
                <b>{look.label}</b>
              </div>
              {flag.prescribed_at && flag.kind === "pair" && (
                <p>
                  {flag.medicines[1]} is from <b>{flag.prescribed_at}</b>.
                </p>
              )}
              <p>{flag.why}</p>
              <p className="font-bold">{flag.action}</p>
              {flag.source && <SourceLink source={flag.source} />}
              {canReplace && (
                <Button
                  color="white"
                  className="mt-3 w-full"
                  onClick={() => onReplace(flag.current_medicine_id!)}
                >
                  The new one replaces it. Stop the old one
                </Button>
              )}
            </motion.li>
          );
        })}
      </AnimatePresence>
    </ul>
  );
}