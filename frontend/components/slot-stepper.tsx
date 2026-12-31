"use client";

/** Choose tablets for morning, afternoon and night, the way a prescription writes 1-0-1. */

import { slotNames } from "@/lib/format";
import type { Slot } from "@/lib/types";
import { Icon, SlotIcon } from "./ui/icons";

export type SlotCounts = Record<Slot, number>;
const SLOTS: Slot[] = ["morning", "noon", "night"];
const MAX_TABLETS = 6;

interface SlotStepperProps {
  value: SlotCounts;
  onChange: (value: SlotCounts) => void;
}

export function SlotStepper({ value, onChange }: SlotStepperProps) {
  const change = (slot: Slot, by: number) =>
    onChange({
      ...value,
      [slot]: Math.min(MAX_TABLETS, Math.max(0, value[slot] + by)),
    });

  return (
    <div className="grid grid-cols-3 gap-2" role="group" aria-label="Tablets at each time">
      {SLOTS.map((slot) => (
        <div
          key={slot}
          className={`flex flex-col items-center gap-1 rounded-2xl p-2 ${
            value[slot] > 0 ? "bg-marigold" : "bg-ink/8"
          }`}
        >
          <SlotIcon slot={slot} />
          <span className="text-base font-bold">{slotNames[slot]}</span>
          <div className="flex items-center">
            <button
              type="button"
              aria-label={`Fewer in the ${slotNames[slot].toLowerCase()}`}
              onClick={() => change(slot, -1)}
              className="grid size-11 place-items-center rounded-full hover:bg-white/60"
            >
              <Icon name="minus" className="size-5" />
            </button>
            <output className="w-5 text-center font-display text-3xl font-extrabold leading-none">
              {value[slot]}
            </output>
            <button
              type="button"
              aria-label={`More in the ${slotNames[slot].toLowerCase()}`}
              onClick={() => change(slot, 1)}
              className="grid size-11 place-items-center rounded-full hover:bg-white/60"
            >
              <Icon name="plus" className="size-5" />
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
