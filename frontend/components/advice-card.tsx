"use client";

/** What a number or a wound sign means, and what to do now. */

import { motion } from "motion/react";
import { site } from "@/lib/site";
import type { Advice } from "@/lib/types";
import { SourceLink } from "./ui/basics";
import { Icon } from "./ui/icons";

const adviceColors: Record<Advice["level"], string> = {
  ok: "bg-leaf-light text-ink",
  watch: "bg-marigold text-ink",
  high: "bg-tangerine text-ink",
  low: "bg-hibiscus text-white",
  urgent: "bg-hibiscus text-white",
};

export function AdviceCard({ advice }: { advice: Advice }) {
  const isAlarm = advice.level === "urgent" || advice.level === "low";
  return (
    <motion.div
      role={isAlarm ? "alert" : "status"}
      initial={{ scale: 0.85, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      className={`rounded-3xl p-5 ${adviceColors[advice.level]}`}
    >
      <h3 className="text-3xl">{advice.title}</h3>
      <p className="mt-1 text-xl">{advice.action}</p>
      {advice.source && <SourceLink source={advice.source} />}
      {isAlarm && (
        <a
          href={`tel:${site.emergencyNumber}`}
          className="mt-3 flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-white text-xl font-bold text-hibiscus"
        >
          <Icon name="phone" />
          Call {site.emergencyNumber}
        </a>
      )}
    </motion.div>
  );
}
