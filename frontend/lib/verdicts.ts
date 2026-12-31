import type { FoodVerdict, PairLevel } from "./types";

interface Look {
  label: string;
  color: string;
  text: string;
}

/** Most important first. The word always comes with the colour, never colour alone. */
export const verdictLooks: Record<FoodVerdict, Look> = {
  avoid: { label: "Avoid", color: "#d61f5c", text: "#ffffff" },
  gap: { label: "Keep a gap", color: "#ff7a2f", text: "#2a1033" },
  limit: { label: "Go easy", color: "#ffb91d", text: "#2a1033" },
  steady: { label: "Keep it steady", color: "#5a2a9c", text: "#ffffff" },
  unknown: { label: "Not in our list", color: "#e9ddfb", text: "#2a1033" },
  helps: { label: "Goes well", color: "#35b56a", text: "#2a1033" },
  none_listed: { label: "No listed caution", color: "#ffffff", text: "#2a1033" },
};

const verdictOrder = Object.keys(verdictLooks) as FoodVerdict[];
export const compareVerdicts = (a: FoodVerdict, b: FoodVerdict) =>
  verdictOrder.indexOf(a) - verdictOrder.indexOf(b);
export const needsCare = (verdict: FoodVerdict) =>
  ["avoid", "gap", "limit", "steady"].includes(verdict);

export const pairLooks: Record<PairLevel, Look> = {
  serious: { label: "Do not mix without asking", color: "#d61f5c", text: "#ffffff" },
  ask: { label: "Ask first", color: "#ffb91d", text: "#2a1033" },
  gap: { label: "Take them apart", color: "#ff7a2f", text: "#2a1033" },
  mild: { label: "Usually fine", color: "#35b56a", text: "#2a1033" },
  none_listed: { label: "No listed caution", color: "#ffffff", text: "#2a1033" },
  unknown: { label: "Not in our list", color: "#e9ddfb", text: "#2a1033" },
};
