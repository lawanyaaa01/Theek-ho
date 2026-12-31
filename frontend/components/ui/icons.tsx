import type { ReactNode } from "react";
import type { Slot } from "@/lib/types";

const paths = {
  today: (
    <path d="M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10ZM12 1.500v2.500M12 20v2.500M1.500 12H4M20 12h2.500M4.500 4.500l1.800 1.800M17.700 17.700l1.800 1.800M4.500 19.500l1.800-1.800M17.700 6.300l1.800-1.800" />
  ),
  medicines: <path d="M8 4h8a5 5 0 0 1 0 10H8A5 5 0 0 1 8 4ZM12 4v10M6 20h12" />,
  food: (
    <path d="M2.500 11.500h19a9.500 9.500 0 0 1-19 0ZM8 7.500c0-2.500 2-2 2-4.500M14 7.500c0-2.500 2-2 2-4.500" />
  ),
  safety: (
    <path d="M12 2.500l8 3v6c0 5-3.500 8.500-8 10-4.500-1.500-8-5-8-10v-6ZM12 8v5M12 16.200v.3" />
  ),
  visits: <path d="M4 6h16v15H4ZM4 11h16M8 3v5M16 3v5" />,
  bell: <path d="M6 17V11a6 6 0 0 1 12 0v6l2 2H4ZM10 21.500h4" />,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  phone: (
    <path d="M5 3h4l2 5-2.500 2a12 12 0 0 0 5.500 5.500l2-2.500 5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2Z" />
  ),
  check: <path d="M4.500 12.500l5 5L20 7" />,
  cross: <path d="M6 6l12 12M18 6L6 18" />,
  plus: <path d="M12 4v16M4 12h16" />,
  minus: <path d="M4 12h16" />,
  camera: <path d="M3 8h4l2-3h6l2 3h4v12H3ZM12 10a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7Z" />,
  file: <path d="M6 2.500h8l5 5v14H6ZM14 2.500v5h5M9 13h7M9 17h5" />,
  people: (
    <path d="M8.500 5a3.500 3.500 0 1 0 0 7 3.500 3.500 0 0 0 0-7ZM2 20c0-4 3-6 6.500-6s6.500 2 6.500 6M17 7a3 3 0 1 1 0 6M18 15c2.500.5 4 2 4 5" />
  ),
  print: <path d="M7 8V3h10v5M7 17H4V9h16v8h-3M7 14h10v7H7Z" />,
  back: <path d="M15 5l-7 7 7 7" />,
  heart: (
    <path d="M12 20.500S3.500 15.500 3.500 9.300A4.600 4.600 0 0 1 12 6.800a4.600 4.600 0 0 1 8.500 2.500c0 6.200-8.500 11.200-8.500 11.200Z" />
  ),
  drop: <path d="M12 3s7 7.200 7 11.500a7 7 0 0 1-14 0C5 10.200 12 3 12 3ZM9 15a3 3 0 0 0 3 3" />,
  bandage: (
    <path d="M4.500 13.500l9-9a4.200 4.200 0 0 1 6 6l-9 9a4.200 4.200 0 0 1-6-6ZM9 9l6 6M11.500 12h.01M12.500 10.500h.01M10.500 13.500h.01" />
  ),
  shop: (
    <path d="M4 10v10h16V10M3 10l2-6h14l2 6a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0ZM10 20v-5h4v5" />
  ),
  passport: <path d="M5 3h14v18H5ZM12 7.500a3 3 0 1 0 0 6 3 3 0 0 0 0-6ZM9 17.500h6" />,
  settings: <path d="M4 7h9M17 7h3M4 17h3M11 17h9M15 4.500v5M9 14.500v5" />,
} satisfies Record<string, ReactNode>;

export type IconName = keyof typeof paths;

export function Icon({ name, className = "size-6" }: { name: IconName; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className={`shrink-0 ${className}`}
    >
      {paths[name]}
    </svg>
  );
}

export function SlotIcon({ slot, className = "size-8" }: { slot: Slot; className?: string }) {
  if (slot === "night") {
    return (
      <svg viewBox="0 0 40 40" aria-hidden className={`shrink-0 ${className}`}>
        <circle cx="20" cy="20" r="19" fill="#241447" />
        <path d="M29 24a11 11 0 1 1-12-15 9 9 0 0 0 12 15Z" fill="#fff3c4" />
        <circle cx="28" cy="12" r="1.500" fill="#fff" />
      </svg>
    );
  }
  const isNoon = slot === "noon";
  return (
    <svg viewBox="0 0 40 40" aria-hidden className={`shrink-0 ${className}`}>
      <circle cx="20" cy="20" r="19" fill={isNoon ? "#6fd0ff" : "#ff9e5e"} />
      <circle
        cx="20"
        cy={isNoon ? 20 : 26}
        r="8.500"
        fill="#ffb91d"
        stroke="#fff"
        strokeWidth="2.500"
      />
      {!isNoon && <path d="M1.500 26h37A19 19 0 0 1 1.500 26Z" fill="#35b56a" />}
    </svg>
  );
}
