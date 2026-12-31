"use client";

/** A person with glowing spots where a medicine's listed side effects are felt. */

import type { BodyRegion } from "@/lib/types";

export const REGION_NAMES: Record<BodyRegion, string> = {
  head: "Head",
  mouth: "Mouth",
  throat: "Throat",
  chest: "Chest",
  stomach: "Stomach",
  kidneys: "Lower back and pee",
  back: "Back",
  skin: "Skin",
  legs: "Legs and feet",
  whole_body: "Whole body",
};

const SPOTS: Record<BodyRegion, [number, number]> = {
  head: [120, 34],
  mouth: [120, 86],
  throat: [120, 100],
  chest: [104, 136],
  stomach: [122, 184],
  kidneys: [96, 212],
  back: [148, 150],
  skin: [54, 190],
  legs: [98, 318],
  whole_body: [146, 250],
};

interface BodyMapProps {
  regions: { region: BodyRegion; serious: boolean }[];
  selected: BodyRegion | null;
  onSelect: (region: BodyRegion) => void;
}

export function BodyMap({ regions, selected, onSelect }: BodyMapProps) {
  return (
    <div className="relative mx-auto aspect-[240/400] w-full max-w-[300px]">
      <svg viewBox="0 0 240 400" aria-hidden className="size-full" fill="none">
        <ellipse cx="120" cy="388" rx="76" ry="9" fill="#2a1033" opacity="0.18" />
        <path
          d="M98 262L92 366M142 262L148 366"
          stroke="#2d6cdf"
          strokeWidth="38"
          strokeLinecap="round"
        />
        <path d="M84 378h20M136 378h20" stroke="#2a1033" strokeWidth="16" strokeLinecap="round" />
        <path
          d="M72 128L48 214M168 128L192 214"
          stroke="#ffb91d"
          strokeWidth="30"
          strokeLinecap="round"
        />
        <circle cx="46" cy="224" r="14" fill="#c98a5b" />
        <circle cx="194" cy="224" r="14" fill="#c98a5b" />
        <path d="M66 132Q66 104 98 102H142Q174 104 174 132L166 276H74Z" fill="#ffb91d" />
        <path d="M120 104V276" stroke="#e08a00" strokeWidth="3" />
        <circle cx="120" cy="150" r="3" fill="#e08a00" />
        <circle cx="120" cy="190" r="3" fill="#e08a00" />
        <circle cx="120" cy="230" r="3" fill="#e08a00" />
        <path d="M106 84h28v20q-14 12-28 0Z" fill="#b5754a" />
        <circle cx="120" cy="54" r="38" fill="#c98a5b" />
        <path d="M82 52C78 14 162 14 158 52 150 36 138 32 120 32S90 36 82 52Z" fill="#f1f1f1" />
        <path
          d="M100 62a7 6 0 1 0 14 0 7 6 0 1 0-14 0M126 62a7 6 0 1 0 14 0 7 6 0 1 0-14 0M114 61h12"
          stroke="#2a1033"
          strokeWidth="2.500"
        />
        <path d="M106 75q14-8 28 0" stroke="#f1f1f1" strokeWidth="6" strokeLinecap="round" />
        <path d="M112 83q8 5 16 0" stroke="#7c3f1d" strokeWidth="3" strokeLinecap="round" />
      </svg>
      {regions.map(({ region, serious }, index) => {
        const [x, y] = SPOTS[region];
        const color = serious ? "#d61f5c" : "#5a2a9c";
        return (
          <button
            key={region}
            type="button"
            onClick={() => onSelect(region)}
            aria-pressed={selected === region}
            aria-label={`${REGION_NAMES[region]}${serious ? ", has a serious sign" : ""}`}
            className="absolute grid size-12 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full"
            style={{ left: `${(x / 240) * 100}%`, top: `${(y / 400) * 100}%` }}
          >
            <span
              className="animate-ripple absolute size-7 rounded-full"
              style={{ background: color, animationDelay: `${index * 0.25}s` }}
            />
            <span
              className={`relative grid place-items-center rounded-full border-[3px] border-white font-display text-sm font-extrabold text-white transition-all ${
                selected === region ? "size-10" : "size-7"
              }`}
              style={{ background: color }}
            >
              {serious ? "!" : ""}
            </span>
          </button>
        );
      })}
    </div>
  );
}
