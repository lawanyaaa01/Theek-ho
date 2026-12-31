"use client";

/** Every dose as a coloured patch. Patterns such as "nights slip" show at a glance. */

import { motion } from "motion/react";
import { formatDay, formatDayNumber, slotNames, statusNames } from "@/lib/format";
import type { CellStatus, GridDay, Slot } from "@/lib/types";
import { SlotIcon } from "./ui/icons";

const looks: Record<CellStatus, { style: string; mark: string }> = {
  taken: { style: "bg-leaf-bright text-ink", mark: "✓" },
  skipped: { style: "bg-hibiscus text-white", mark: "✕" },
  no_answer: { style: "bg-marigold text-ink", mark: "?" },
  due: { style: "bg-white text-ink ring-2 ring-inset ring-ink", mark: "!" },
  upcoming: {
    style: "border-2 border-dashed border-ink/40 text-ink",
    mark: "",
  },
  none: { style: "bg-ink/8", mark: "" },
};
const SLOTS: Slot[] = ["morning", "noon", "night"];

export function DoseQuilt({ grid }: { grid: GridDay[] }) {
  const usedSlots = SLOTS.filter((slot) => grid.some((day) => day[slot] !== "none"));
  return (
    <table className="w-full table-fixed border-separate border-spacing-1">
      <caption className="sr-only">Doses day by day</caption>
      <thead>
        <tr>
          <th className="w-9">
            <span className="sr-only">Time of day</span>
          </th>
          {grid.map((day) => (
            <th key={day.day} scope="col" className="text-sm font-bold">
              <span aria-hidden>{formatDayNumber(day.day)}</span>
              <span className="sr-only">{formatDay(day.day)}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {usedSlots.map((slot, row) => (
          <tr key={slot}>
            <th scope="row">
              <SlotIcon slot={slot} className="size-7" />
              <span className="sr-only">{slotNames[slot]}</span>
            </th>
            {grid.map((day, column) => {
              const status = day[slot];
              return (
                <td key={day.day} className="p-0">
                  <motion.span
                    initial={{ rotateY: 90 }}
                    animate={{ rotateY: 0 }}
                    transition={{
                      delay: 0.03 * column + 0.08 * row,
                      duration: 0.35,
                    }}
                    title={`${formatDay(day.day)}, ${slotNames[slot]}: ${statusNames[status]}`}
                    className={`grid h-9 place-items-center rounded-md text-base font-extrabold sm:h-11 ${looks[status].style}`}
                  >
                    <span aria-hidden>{looks[status].mark}</span>
                    <span className="sr-only">{statusNames[status]}</span>
                  </motion.span>
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function QuiltKey() {
  const shown: CellStatus[] = ["taken", "skipped", "no_answer"];
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1">
      {shown.map((status) => (
        <li key={status} className="flex items-center gap-2">
          <span
            aria-hidden
            className={`grid size-6 place-items-center rounded text-sm font-extrabold ${looks[status].style}`}
          >
            {looks[status].mark}
          </span>
          {status === "no_answer" ? "No answer, may have been taken" : statusNames[status]}
        </li>
      ))}
    </ul>
  );
}
