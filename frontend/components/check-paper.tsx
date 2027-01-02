"use client";

/** Somebody checks every line that was read from the paper before anything is saved. */

import { useState } from "react";
import useSWR from "swr";
import { api, messageOf } from "@/lib/api";
import { indianDay, timingNames, toIndianTime } from "@/lib/format";
import type { FoodTiming, Paper, PaperSaved, SafetyFlag } from "@/lib/types";
import { usePrivateFile } from "./private-image";
import { MedicineListCredits } from "./medicine-list-credits";
import { SafetyFlags } from "./safety-flags";
import { type SlotCounts, SlotStepper } from "./slot-stepper";
import { Button, ErrorNote, Field } from "./ui/basics";
import { Choices } from "./ui/choices";
import { Icon } from "./ui/icons";

const DAY_MS = 24 * 60 * 60 * 1000;
const DEFAULT_VISIT_TIME = "10:00";
const TIMINGS = (Object.keys(timingNames) as FoodTiming[]).map((value) => ({
  value,
  label: timingNames[value],
}));

interface MedicineDraft extends SlotCounts {
  id: number;
  name: string;
  strength: string;
  days: string;
  food_timing: FoodTiming;
  isChecked: boolean;
  wasUnclear: boolean;
}

interface VisitDraft {
  id: number;
  title: string;
  day: string;
  time: string;
}

function PaperPhoto({ path }: { path: string }) {
  const file = usePrivateFile(path);
  if (!file) return null;
  if (file.isPdf) {
    return (
      <a
        href={file.url}
        target="_blank"
        rel="noreferrer"
        className="font-bold underline underline-offset-4"
      >
        Open the paper beside this
      </a>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- a private file held in memory
    <img src={file.url} alt="The paper" className="w-full rounded-2xl" />
  );
}

function lastDay(days: string): string | null {
  if (!days) return null;
  return indianDay(new Date(Date.now() + (Number(days) - 1) * DAY_MS));
}

interface CheckPaperProps {
  /** "me" for the patient, or the patient's id for hospital staff. */
  patientId: string;
  paper: Paper;
  canDecide: boolean;
  onSaved: (result: PaperSaved) => void;
}

/** Asks the server again whenever a name or a replaced medicine changes. */
function useSafetyFlags(patientId: string, names: string[], replaces: string[]) {
  const wanted = names.map((name) => name.trim()).filter(Boolean);
  const { data = [] } = useSWR<SafetyFlag[]>(
    wanted.length > 0 ? ["safety", patientId, ...wanted, "without", ...replaces] : null,
    () =>
      api.post(`/patients/${patientId}/papers/check`, {
        medicines: wanted,
        replaces,
      }),
    { keepPreviousData: true },
  );
  return data;
}

export function CheckPaper({ patientId, paper, canDecide, onSaved }: CheckPaperProps) {
  const reading = paper.reading!;
  const isOwn = patientId === "me";
  const [hospital, setHospital] = useState(reading.hospital || paper.hospital);
  const [doctorName, setDoctorName] = useState(reading.doctor_name);
  const [reason, setReason] = useState(reading.reason);
  const [replaces, setReplaces] = useState<string[]>([]);
  const [decisionNote, setDecisionNote] = useState("");
  const [medicines, setMedicines] = useState<MedicineDraft[]>(() =>
    reading.medicines.map((medicine, id) => ({
      id,
      name: medicine.name,
      strength: medicine.strength,
      morning: medicine.morning,
      noon: medicine.noon,
      night: medicine.night,
      days: medicine.days ? String(medicine.days) : "",
      food_timing: medicine.food_timing,
      isChecked: false,
      wasUnclear: medicine.unclear,
    })),
  );
  const [visits, setVisits] = useState<VisitDraft[]>(() =>
    reading.visits.map((visit, id) => ({
      id,
      title: visit.title,
      day: visit.on,
      time: DEFAULT_VISIT_TIME,
    })),
  );
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const left = medicines.filter((medicine) => !medicine.isChecked).length;
  const flags = useSafetyFlags(
    patientId,
    medicines.map((medicine) => medicine.name),
    replaces,
  );
  const isSerious = flags.some((flag) => flag.level === "serious");
  const needsReason = isSerious && canDecide && !decisionNote.trim();
  const finishLabel = isOwn
    ? "Make my daily plan"
    : isSerious && !canDecide
      ? "Send to the doctor to decide"
      : "Save for the patient";

  const edit = (id: number, change: Partial<MedicineDraft>) =>
    setMedicines(
      medicines.map((item) => (item.id === id ? { ...item, isChecked: false, ...change } : item)),
    );
  const editVisit = (id: number, change: Partial<VisitDraft>) =>
    setVisits(visits.map((item) => (item.id === id ? { ...item, ...change } : item)));

  async function save() {
    setIsSaving(true);
    setProblem("");
    try {
      const result = await api.post<PaperSaved>(
        `/patients/${patientId}/papers/${paper.id}/confirm`,
        {
          hospital,
          doctor_name: doctorName,
          reason,
          replaces,
          decision_note: decisionNote,
          warning_signs: reading.warning_signs,
          medicines: medicines.map((medicine) => ({
            name: medicine.name,
            strength: medicine.strength,
            morning: medicine.morning,
            noon: medicine.noon,
            night: medicine.night,
            food_timing: medicine.food_timing,
            ends_on: lastDay(medicine.days),
          })),
          visits: visits
            .filter((visit) => visit.day)
            .map((visit) => ({
              title: visit.title,
              starts_at: toIndianTime(visit.day, visit.time),
            })),
        },
      );
      onSaved(result);
    } catch (error) {
      setProblem(messageOf(error));
      setIsSaving(false);
    }
  }

  return (
    <div className="grid grid-cols-1 items-start gap-6 text-ink lg:grid-cols-[1.6fr_1fr]">
      <div className="space-y-4">
        <div className="rounded-3xl bg-marigold p-5">
          <h2 className="text-3xl">
            {left === 0 ? "Everything is checked" : `${left} of ${medicines.length} left to check`}
          </h2>
          <p>Hold the paper next to this. Fix anything that is wrong, then tick it.</p>
          <div className="mt-3 flex gap-1.5" aria-hidden>
            {medicines.map((medicine) => (
              <span
                key={medicine.id}
                className={`h-4 flex-1 rounded-full transition-colors ${medicine.isChecked ? "bg-leaf" : "bg-white"}`}
              />
            ))}
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 rounded-3xl bg-white p-5 sm:grid-cols-2">
          <Field
            id="hospital"
            label="Hospital or clinic"
            value={hospital}
            maxLength={120}
            onChange={(event) => setHospital(event.target.value)}
          />
          <Field
            id="doctor-name"
            label="Doctor"
            value={doctorName}
            maxLength={80}
            onChange={(event) => setDoctorName(event.target.value)}
          />
          <div className="sm:col-span-2">
            <Field
              id="reason"
              label="What it is for"
              value={reason}
              maxLength={300}
              onChange={(event) => setReason(event.target.value)}
            />
          </div>
        </div>
        {medicines.map((medicine) => (
          <fieldset
            key={medicine.id}
            className={`space-y-3 rounded-3xl p-5 transition-colors ${medicine.isChecked ? "bg-leaf-light" : "bg-white"}`}
          >
            <legend className="sr-only">{medicine.name}</legend>
            {medicine.wasUnclear && !medicine.isChecked && (
              <p className="rounded-xl bg-tangerine p-3 font-bold">
                We could not read this one clearly. Please set the times yourself.
              </p>
            )}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-[2fr_1fr_1fr]">
              <Field
                id={`name-${medicine.id}`}
                label="Medicine"
                value={medicine.name}
                maxLength={80}
                onChange={(event) => edit(medicine.id, { name: event.target.value })}
              />
              <Field
                id={`strength-${medicine.id}`}
                label="Strength"
                value={medicine.strength}
                maxLength={30}
                onChange={(event) => edit(medicine.id, { strength: event.target.value })}
              />
              <Field
                id={`days-${medicine.id}`}
                label="For days"
                type="number"
                min={1}
                max={365}
                placeholder="No end"
                value={medicine.days}
                onChange={(event) => edit(medicine.id, { days: event.target.value })}
              />
            </div>
            <SlotStepper value={medicine} onChange={(slots) => edit(medicine.id, slots)} />
            {medicine.morning + medicine.noon + medicine.night === 0 && (
              <p>All zero means “only when needed”, so there will be no reminders.</p>
            )}
            <Choices
              label="When to take it"
              options={TIMINGS}
              value={medicine.food_timing}
              onChange={(food_timing) => edit(medicine.id, { food_timing })}
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button
                color="plain"
                className="px-0"
                onClick={() => setMedicines(medicines.filter((item) => item.id !== medicine.id))}
              >
                Not on the paper
              </Button>
              <Button
                color={medicine.isChecked ? "leaf" : "ink"}
                aria-pressed={medicine.isChecked}
                disabled={!medicine.name.trim()}
                onClick={() => edit(medicine.id, { isChecked: !medicine.isChecked })}
              >
                <Icon name="check" />
                {medicine.isChecked ? "Checked" : "Matches the paper"}
              </Button>
            </div>
          </fieldset>
        ))}
        {visits.map((visit) => (
          <div
            key={visit.id}
            className="grid grid-cols-1 gap-3 rounded-3xl bg-sky-light p-5 sm:grid-cols-[2fr_1fr_1fr]"
          >
            <Field
              id={`visit-${visit.id}`}
              label="Appointment"
              value={visit.title}
              onChange={(event) => editVisit(visit.id, { title: event.target.value })}
            />
            <Field
              id={`visit-day-${visit.id}`}
              label="Day"
              type="date"
              value={visit.day}
              onChange={(event) => editVisit(visit.id, { day: event.target.value })}
            />
            <Field
              id={`visit-time-${visit.id}`}
              label="Time"
              type="time"
              value={visit.time}
              onChange={(event) => editVisit(visit.id, { time: event.target.value })}
            />
          </div>
        ))}
        {isSerious && !isOwn && !canDecide && (
          <p className="rounded-3xl bg-hibiscus p-5 text-xl font-bold text-white">
            Nothing starts yet. A doctor on this patient’s list gets a message and decides. Please
            also tell the doctor yourself.
          </p>
        )}
        {isSerious && isOwn && (
          <p className="rounded-3xl bg-hibiscus p-5 text-xl font-bold text-white">
            Call your doctor or pharmacist about the red caution before the first dose.
          </p>
        )}
        {isSerious && canDecide && (
          <div className="rounded-3xl bg-white p-5">
            <Field
              id="decision-note"
              label="Doctor: why is this right for the patient?"
              value={decisionNote}
              maxLength={300}
              onChange={(event) => setDecisionNote(event.target.value)}
            />
            <p className="mt-1">It is saved in the passport for every other doctor to read.</p>
          </div>
        )}
        {problem && <ErrorNote message={problem} />}
        <Button
          color="leaf"
          className="min-h-16 w-full text-2xl"
          disabled={left > 0 || medicines.length === 0 || isSaving || needsReason}
          onClick={save}
        >
          {isSaving ? "Saving…" : left > 0 ? `Check ${left} more first` : finishLabel}
        </Button>
      </div>
      <aside className="space-y-4 lg:sticky lg:top-24">
        <section className="rounded-3xl bg-white p-5" aria-live="polite">
          <h2 className="mb-3 text-2xl">
            {flags.length === 0
              ? "No caution in our list"
              : isOwn
                ? "With what you take now"
                : "With what the patient takes now"}
          </h2>
          <SafetyFlags flags={flags} onReplace={(id) => setReplaces([...replaces, id])} />
          <p className="mt-3 text-base">
            Our list does not cover everything. No caution here does not mean it is safe. A
            pharmacist can check more.
          </p>
          <MedicineListCredits />
        </section>
        {paper.has_file && (
          <section className="rounded-3xl bg-white p-5">
            <h2 className="mb-3 text-2xl">The paper</h2>
            <PaperPhoto path={`/patients/${patientId}/papers/${paper.id}/file`} />
          </section>
        )}
      </aside>
    </div>
  );
}