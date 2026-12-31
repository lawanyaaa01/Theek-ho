"use client";

/** A painted double door that swings open when you point at it, tap it or tab to it. */

import type { ReactNode } from "react";

interface DoorProps {
  title: string;
  text: string;
  frameColor: string;
  leafColor: string;
  panelColor: string;
  isBusy: boolean;
  onOpen: () => void;
  children: ReactNode;
}

function Leaf({ side, color, panel }: { side: "left" | "right"; color: string; panel: string }) {
  const isLeft = side === "left";
  return (
    <span
      className={`absolute inset-y-0 w-1/2 transition-transform duration-700 ease-out ${
        isLeft
          ? "left-0 origin-left group-hover:[transform:rotateY(-68deg)] group-focus-visible:[transform:rotateY(-68deg)] group-aria-busy:[transform:rotateY(-80deg)]"
          : "right-0 origin-right group-hover:[transform:rotateY(68deg)] group-focus-visible:[transform:rotateY(68deg)] group-aria-busy:[transform:rotateY(80deg)]"
      }`}
      style={{ background: color }}
    >
      {[8, 38, 68].map((top) => (
        <span
          key={top}
          className="absolute inset-x-[14%] h-[24%] rounded-md"
          style={{ top: `${top}%`, background: panel }}
        >
          <svg viewBox="0 0 60 60" className="mx-auto h-full p-2" aria-hidden>
            {[0, 45, 90, 135].map((angle) => (
              <ellipse
                key={angle}
                cx="30"
                cy="30"
                rx="6"
                ry="24"
                fill={color}
                transform={`rotate(${angle} 30 30)`}
              />
            ))}
            <circle cx="30" cy="30" r="6" fill="#ffb91d" />
          </svg>
        </span>
      ))}
      <span
        className={`absolute top-1/2 size-4 rounded-full border-2 border-ink bg-marigold ${
          isLeft ? "right-1.5" : "left-1.5"
        }`}
      />
    </span>
  );
}

export function Door(props: DoorProps) {
  return (
    <button
      type="button"
      onClick={props.onOpen}
      aria-busy={props.isBusy}
      disabled={props.isBusy}
      className="group block w-full text-left"
    >
      <span
        className="relative block aspect-[4/5] overflow-hidden rounded-t-[999px] border-[14px] border-b-0 sm:border-[18px] sm:border-b-0"
        style={{
          borderColor: props.frameColor,
          perspective: "900px",
          background: props.panelColor,
        }}
      >
        <span className="absolute inset-0">{props.children}</span>
        <Leaf side="left" color={props.leafColor} panel={props.panelColor} />
        <Leaf side="right" color={props.leafColor} panel={props.panelColor} />
      </span>
      <span className="block h-4 rounded-b-lg" style={{ background: props.frameColor }} />
      <span className="mt-4 block font-display text-3xl font-extrabold leading-none">
        {props.isBusy ? "Opening…" : props.title}
      </span>
      <span className="mt-1 block">{props.text}</span>
    </button>
  );
}
