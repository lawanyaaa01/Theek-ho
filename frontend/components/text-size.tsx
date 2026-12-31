"use client";

/** Bigger letters for the whole app, remembered on this phone. */

import { useEffect, useSyncExternalStore } from "react";
import { Choices } from "./ui/choices";

type Size = "normal" | "big" | "bigger";
const STORAGE_KEY = "text-size";
const CHANGED = "text-size-changed";
const scale: Record<Size, number> = { normal: 1, big: 1.15, bigger: 1.3 };
const options: { value: Size; label: string }[] = [
  { value: "normal", label: "Normal" },
  { value: "big", label: "Big" },
  { value: "bigger", label: "Bigger" },
];

function readSize(): Size {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    return saved === "big" || saved === "bigger" ? saved : "normal";
  } catch {
    return "normal"; // Private windows can refuse storage.
  }
}

function applyTextSize() {
  const size = scale[readSize()];
  document.documentElement.style.fontSize = `${size * 100}%`;
  document.documentElement.style.setProperty("--text-scale", String(size));
}

function saveSize(size: Size) {
  try {
    window.localStorage.setItem(STORAGE_KEY, size);
  } catch {
    return;
  }
  applyTextSize();
  window.dispatchEvent(new Event(CHANGED));
}

function listen(onChange: () => void) {
  window.addEventListener(CHANGED, onChange);
  return () => window.removeEventListener(CHANGED, onChange);
}

export function TextSizeChoice() {
  const size = useSyncExternalStore(listen, readSize, () => "normal" as Size);
  return (
    <Choices label="Letters on this phone" options={options} value={size} onChange={saveSize} />
  );
}

/** Placed once in the root layout, so every page opens with the chosen size. */
export function RememberedTextSize() {
  useEffect(applyTextSize, []);
  return null;
}
