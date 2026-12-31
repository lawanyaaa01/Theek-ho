/** The JSON shapes the API sends. They mirror backend/app/schemas.py. */

export type Role = "patient" | "doctor" | "family" | "staff" | "pharmacist" | "admin";
export type Slot = "morning" | "noon" | "night";
export type FoodTiming = "any_time" | "before_food" | "with_food" | "after_food";
export type CellStatus = "none" | "upcoming" | "due" | "taken" | "skipped" | "no_answer";

export interface User {
  id: string;
  email: string | null;
  full_name: string;
  role: Role;
  workplace: string;
  is_approved: boolean;
  is_demo: boolean;
}

export interface Session {
  access_token: string;
  expires_in: number;
  user: User;
}

export interface Medicine {
  id: string;
  name: string;
  strength: string;
  catalog_key: string | null;
  morning: number;
  noon: number;
  night: number;
  food_timing: FoodTiming;
  starts_on: string;
  ends_on: string | null;
  stock: number | null;
  days_left: number | null;
  used_for: string | null;
  times: string[];
}

export interface Dose {
  medicine_id: string;
  medicine_name: string;
  strength: string;
  tablets: number;
  food_timing: FoodTiming;
  due_on: string;
  slot: Slot;
  due_at: string;
  status: Exclude<CellStatus, "none">;
}

export interface Day {
  day: string;
  day_number: number | null;
  doses: Dose[];
}

export type GridDay = { day: string } & Record<Slot, CellStatus>;

export interface Source {
  name: string;
  url: string;
}

export interface Food {
  key: string;
  name: string;
  name_hi: string;
}

export type FoodVerdict =
  "avoid" | "gap" | "limit" | "steady" | "helps" | "none_listed" | "unknown";

export interface FoodResult {
  food: string;
  key: string | null;
  verdict: FoodVerdict;
  cautions: {
    medicine: string;
    verdict: FoodVerdict;
    why: string;
    gap: string | null;
    source: Source;
  }[];
}

export interface FoodCheck {
  results: FoodResult[];
  checked_medicines: string[];
  unchecked_medicines: string[];
}

export interface ThaliPhoto {
  found: Food[];
  not_in_list: string[];
}

export type BodyRegion =
  | "head"
  | "mouth"
  | "throat"
  | "chest"
  | "stomach"
  | "kidneys"
  | "back"
  | "skin"
  | "legs"
  | "whole_body";

export interface MedicineEffects {
  key: string;
  name: string;
  used_for: string;
  effects: { label: string; region: BodyRegion; serious: boolean; source: Source }[];
}

export type PairLevel = "serious" | "ask" | "gap" | "mild" | "none_listed" | "unknown";

export interface Pair {
  first: string;
  second: string;
  level: PairLevel;
  why: string;
  action: string;
  source: Source | null;
}

export interface Symptom {
  id: string;
  noted_on: string;
  description: string;
}

export interface SymptomSaved {
  symptom: Symptom;
  also_listed_for: { medicine: string; effect: string; serious: boolean }[];
}

export interface Visit {
  id: string;
  title: string;
  place: string;
  starts_at: string;
  is_done: boolean;
  is_unconfirmed: boolean;
  next_reminders: string[];
}

export interface ReadMedicine {
  name: string;
  strength: string;
  morning: number;
  noon: number;
  night: number;
  days: number | null;
  food_timing: FoodTiming;
  unclear: boolean;
}

export interface Paper {
  id: string;
  status: "reading" | "ready" | "failed" | "needs_doctor" | "confirmed";
  created_at: string;
  problem: string | null;
  reason: string;
  warning_signs: string[];
  has_file: boolean;
  hospital: string;
  doctor_name: string;
  checked_by_staff: boolean;
  decision_note: string;
  reading: {
    hospital: string;
    doctor_name: string;
    reason: string;
    medicines: ReadMedicine[];
    visits: { title: string; on: string }[];
    warning_signs: string[];
  } | null;
}

export interface Prediction {
  made_by: "gemini" | "simple_rule";
  predictions: {
    slot: Slot;
    risk: "low" | "medium" | "high";
    noticed: string;
    why_it_matters: string;
    suggestion: string;
  }[];
}

export interface PatientCard {
  id: string;
  name: string;
  reason: string;
  doses_due: number;
  doses_taken: number;
  needs_attention: string[];
  next_visit: Visit | null;
  grid: GridDay[];
}

export interface Summary {
  patient_id: string;
  patient_name: string;
  reason: string;
  from_day: string;
  to_day: string;
  grid: GridDay[];
  medicines: {
    medicine_id: string;
    name: string;
    strength: string;
    written_as: string;
    due: number;
    taken: number;
    skipped: number;
    no_answer: number;
    is_running: boolean;
  }[];
  pairs: Pair[];
  questions: { id: string; body: string }[];
  symptoms: Symptom[];
  visits: Visit[];
  notes: { id: string; doctor_name: string; body: string; created_at: string }[];
}

export interface CareLink {
  id: string;
  role: Role;
  name: string;
  workplace: string;
  expires_at: string | null;
}

export interface AccessEntry {
  name: string;
  role: Role | "";
  what: string;
  viewed_at: string;
}

export interface Invite {
  code: string;
  role: Role;
  access_days: number | null;
  expires_at: string;
}

export interface Message {
  id: string;
  title: string;
  body: string;
  link: string;
  created_at: string;
  read_at: string | null;
}

export interface NewPatient {
  patient_id: string;
  full_name: string;
  claim_code: string;
  expires_at: string;
}

export interface SafetyFlag {
  kind: "allergy" | "same_ingredient" | "pair" | "not_in_list";
  level: "serious" | "ask" | "gap" | "mild" | "unknown";
  medicines: string[];
  why: string;
  action: string;
  current_medicine_id: string | null;
  prescribed_at: string;
  source: Source | null;
}

export interface PaperSaved {
  paper: Paper;
  flags: SafetyFlag[];
}

export type Diet = "anything" | "eggetarian" | "vegetarian" | "jain" | "vegan";

export interface Profile {
  birth_date: string | null;
  blood_group: string;
  allergies: string[];
  conditions: string[];
  diet: Diet;
  phone: string;
  emergency_name: string;
  emergency_phone: string;
  has_emergency_card: boolean;
  breakfast_at: string;
  lunch_at: string;
  dinner_at: string;
  address: string;
  latitude: number | null;
  longitude: number | null;
  systolic_limit: number | null;
  diastolic_limit: number | null;
  sugar_low_limit: number | null;
  sugar_high_limit: number | null;
}

export type CheckKind = "blood_pressure" | "blood_sugar" | "dressing";
export type SugarMoment = "before_food" | "after_food" | "any_time";
export type AdviceLevel = "ok" | "watch" | "high" | "low" | "urgent";

export interface Advice {
  level: AdviceLevel;
  title: string;
  action: string;
  source: Source | null;
}

export interface Reading {
  id: string;
  kind: CheckKind;
  measured_at: string;
  systolic: number | null;
  diastolic: number | null;
  pulse: number | null;
  sugar_mg_dl: number | null;
  sugar_moment: SugarMoment | null;
  advice: Advice;
}

export interface CareTask {
  id: string;
  kind: CheckKind;
  title: string;
  instructions: string;
  every_days: number;
  ends_on: string | null;
  last_done_at: string | null;
  next_due_on: string | null;
  is_due: boolean;
  days_late: number;
}

export interface Dressing {
  id: string;
  task_id: string;
  changed_at: string;
  pain: number;
  signs: string[];
  note: string;
  has_photo: boolean;
}

export interface HomeChecks {
  tasks: CareTask[];
  readings: Reading[];
  dressings: Dressing[];
  insights: { noticed: string; why_it_matters: string; suggestion: string }[];
  wound_signs: { key: string; label: string }[];
}

export type RecordKind = "lab_report" | "scan" | "prescription" | "other";

export interface HealthRecord {
  id: string;
  kind: RecordKind;
  title: string;
  hospital: string;
  taken_on: string;
  content_type: string;
}

export interface PassportMedicine {
  id: string;
  name: string;
  strength: string;
  written_as: string;
  food_timing: FoodTiming;
  tablets_a_day: number;
  amount_a_day: string;
  since: string;
  until: string | null;
  is_current: boolean;
  hospital: string;
  doctor_name: string;
  checked_by_staff: boolean;
  doses_due: number;
  doses_taken: number;
}

export interface Passport {
  patient_id: string;
  patient_name: string;
  profile: Profile;
  hospitals: string[];
  medicines: PassportMedicine[];
  flags: SafetyFlag[];
  papers: {
    id: string;
    created_at: string;
    status: Paper["status"];
    hospital: string;
    doctor_name: string;
    reason: string;
    has_file: boolean;
    decision_note: string;
  }[];
  records: HealthRecord[];
  latest_readings: Reading[];
}

export interface EmergencyCard {
  name: string;
  age: number | null;
  blood_group: string;
  allergies: string[];
  conditions: string[];
  medicines: string[];
  emergency_name: string;
  emergency_phone: string;
}

export type Meal = "breakfast" | "lunch" | "dinner" | "snack";

export interface Recipe {
  key: string;
  name: string;
  name_hi: string;
  meals: Meal[];
  minutes: number;
  ingredients: { name: string; amount: string }[];
  steps: string[];
  notes: string[];
}

export interface Meals {
  avoid: FoodResult[];
  careful: FoodResult[];
  allergies: string[];
  unchecked_allergies: string[];
  diet: Diet;
  recipes: Recipe[];
  left_out: number;
  checked_medicines: string[];
  unchecked_medicines: string[];
}

export interface NeededMedicine {
  medicine_id: string;
  name: string;
  strength: string;
  tablets: number;
}

export interface PharmacyMatch {
  id: string;
  name: string;
  address: string;
  phone: string;
  latitude: number;
  longitude: number;
  distance_metres: number;
  is_open_now: boolean;
  opens_at: string;
  closes_at: string;
  delivers: boolean;
  has_everything: boolean;
  items: {
    medicine_id: string;
    wanted: string;
    found: string | null;
    is_same_brand: boolean;
    quantity: number;
    status: "in_stock" | "few_left" | "not_found";
    price_paise: number | null;
    updated_at: string | null;
  }[];
  total_paise: number | null;
}

export interface PharmacySearch {
  needed: NeededMedicine[];
  searched_km: number;
  pharmacies: PharmacyMatch[];
}

export interface Order {
  id: string;
  status: "asked" | "ready" | "not_available" | "collected" | "cancelled";
  created_at: string;
  patient_name: string;
  pharmacy_name: string;
  pharmacy_phone: string;
  lines: NeededMedicine[];
  delivery_address: string;
}

export interface Pharmacy {
  id: string;
  name: string;
  address: string;
  phone: string;
  pin_code: string;
  latitude: number;
  longitude: number;
  opens_at: string;
  closes_at: string;
  delivers: boolean;
}

export interface StockItem {
  name: string;
  strength: string;
  quantity: number;
  price_paise: number;
  updated_at: string;
}

export interface StockImport {
  id: string;
  status: "waiting" | "done" | "failed";
  created_at: string;
  rows_saved: number;
  rows_skipped: number;
  problem: string | null;
}

export interface WaitingAccount {
  id: string;
  full_name: string;
  email: string;
  role: Role;
  workplace: string;
  licence_number: string;
  created_at: string;
}
