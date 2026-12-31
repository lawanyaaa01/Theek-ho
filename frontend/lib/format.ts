import type { CellStatus, FoodTiming, Role, Slot } from "./types";

const TIME_ZONE = "Asia/Kolkata";

function format(value: string, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat("en-IN", { timeZone: TIME_ZONE, ...options }).format(
    new Date(value),
  );
}

export const formatDay = (value: string) =>
  format(value, { weekday: "short", day: "numeric", month: "short" });
export const formatLongDay = (value: string) =>
  format(value, { weekday: "long", day: "numeric", month: "long" });
export const formatDate = (value: string) => format(value, { day: "numeric", month: "short" });
export const formatDayNumber = (value: string) => format(value, { day: "numeric" });
export const formatMonth = (value: string) => format(value, { month: "short" });
export const formatTime = (value: string) =>
  format(value, { hour: "numeric", minute: "2-digit" }).toLowerCase();

/** The calendar day in India, as YYYY-MM-DD. */
export function indianDay(value: Date | string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: TIME_ZONE }).format(new Date(value));
}

export function daysFromToday(value: string): number {
  const dayMs = 24 * 60 * 60 * 1000;
  return Math.round((Date.parse(indianDay(value)) - Date.parse(indianDay(new Date()))) / dayMs);
}

export function relativeDay(value: string): string {
  const days = daysFromToday(value);
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days === -1) return "yesterday";
  return days > 0 ? `in ${days} days` : `${-days} days ago`;
}

/** A date and time typed on the phone, sent with India's fixed offset. */
export const toIndianTime = (day: string, time: string) => `${day}T${time}:00+05:30`;

export const slotNames: Record<Slot, string> = {
  morning: "Morning",
  noon: "Afternoon",
  night: "Night",
};

export const statusNames: Record<CellStatus, string> = {
  none: "No dose",
  upcoming: "Later today",
  due: "Due now",
  taken: "Taken",
  skipped: "Skipped",
  no_answer: "No answer",
};

export function writtenAs(medicine: Record<Slot, number>): string {
  const { morning, noon, night } = medicine;
  return morning + noon + night === 0 ? "Only when needed" : `${morning}-${noon}-${night}`;
}

const mealNames: Record<Slot, string> = { morning: "breakfast", noon: "lunch", night: "dinner" };

/** "30 minutes before breakfast", the way a pharmacist says it. */
export function mealWords(slot: Slot, timing: FoodTiming): string {
  const meal = mealNames[slot];
  if (timing === "before_food") return `30 minutes before ${meal}`;
  if (timing === "with_food") return `With ${meal}`;
  if (timing === "after_food") return `30 minutes after ${meal}`;
  return slotNames[slot];
}

export const timingNames: Record<FoodTiming, string> = {
  any_time: "Any time",
  before_food: "Before food",
  with_food: "With food",
  after_food: "After food",
};

export const roleNames: Record<Role, string> = {
  patient: "Patient",
  family: "Family",
  staff: "Hospital staff",
  doctor: "Doctor",
  pharmacist: "Pharmacist",
  admin: "Admin",
};

/** "08:30:00" from the server becomes "8:30 am". */
export function clockTime(value: string): string {
  const [hour = 0, minute = 0] = value.split(":").map(Number);
  const suffix = hour < 12 ? "am" : "pm";
  return `${hour % 12 || 12}:${String(minute).padStart(2, "0")} ${suffix}`;
}

export const rupees = (paise: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(paise / 100);

export const howFar = (metres: number) =>
  metres < 1000
    ? `${Math.max(10, Math.round(metres / 10) * 10)} m`
    : `${(metres / 1000).toFixed(1)} km`;

export function timeAgo(value: string): string {
  const minutes = Math.round((Date.now() - Date.parse(value)) / 60_000);
  if (minutes < 2) return "just now";
  if (minutes < 60) return `${minutes} minutes ago`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `${hours} ${hours === 1 ? "hour" : "hours"} ago` : formatDay(value);
}
