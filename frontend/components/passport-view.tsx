"use client";

/** The health passport. Every hospital the patient allows sees the same page. */

import { motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { formatDate, timingNames } from "@/lib/format";
import { useSession } from "@/lib/session";
import type { HealthRecord, Passport, PassportMedicine, RecordKind } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { SafetyFlags } from "./safety-flags";
import { Button, ErrorNote, Field, Loading } from "./ui/basics";
import { Choices } from "./ui/choices";
import { Icon } from "./ui/icons";

const recordKinds: { value: RecordKind; label: string }[] = [
  { value: "lab_report", label: "Lab report" },
  { value: "scan", label: "Scan" },
  { value: "prescription", label: "Prescription" },
  { value: "other", label: "Other" },
];
const recordKindNames = Object.fromEntries(recordKinds.map((kind) => [kind.value, kind.label]));
/** Each hospital gets its own stamp colour, so sources are easy to tell apart. */
const stampColors = ["#d61f5c", "#046a72", "#5a2a9c", "#b34700", "#0b6b3c"];

function Stamp({ hospital, index }: { hospital: string; index: number }) {
  const color = stampColors[index % stampColors.length]!;
  return (
    <motion.li
      initial={{ scale: 2.2, opacity: 0, rotate: 12 }}
      animate={{ scale: 1, opacity: 1, rotate: index % 2 ? 5 : -6 }}
      transition={{
        delay: 0.3 + index * 0.35,
        type: "spring",
        stiffness: 260,
        damping: 16,
      }}
      className="grid size-32 place-items-center rounded-full border-[5px] border-double p-3 text-center text-base font-bold leading-tight"
      style={{ borderColor: color, color }}
    >
      {hospital}
    </motion.li>
  );
}

function Facts({ label, values, isAlert }: { label: string; values: string[]; isAlert?: boolean }) {
  return (
    <div>
      <dt className="font-bold">{label}</dt>
      <dd className="mt-1 flex flex-wrap gap-2">
        {values.length === 0 && "Not written down"}
        {values.map((value) => (
          <span
            key={value}
            className={`rounded-xl px-3 py-1 font-bold ${isAlert ? "bg-hibiscus text-white" : "bg-ink/10"}`}
          >
            {value}
          </span>
        ))}
      </dd>
    </div>
  );
}

function MedicineRow({ medicine }: { medicine: PassportMedicine }) {
  const from = [medicine.doctor_name, medicine.hospital].filter(Boolean).join(", ");
  const share = medicine.doses_due > 0 ? medicine.doses_taken / medicine.doses_due : null;
  return (
    <li className="grid grid-cols-1 gap-x-6 gap-y-1 py-4 sm:grid-cols-[1.3fr_1fr_1fr]">
      <div>
        <h3 className="text-2xl">
          {medicine.name} {medicine.strength}
        </h3>
        <p>{from || "Added by the patient"}</p>
        {medicine.checked_by_staff && (
          <p className="flex items-center gap-1 font-bold text-leaf">
            <Icon name="check" className="size-5" />
            Checked by hospital staff
          </p>
        )}
      </div>
      <p>
        <b className="block text-xl">{medicine.written_as}</b>
        {medicine.tablets_a_day > 0 &&
          `${medicine.tablets_a_day} a day${medicine.amount_a_day && `, ${medicine.amount_a_day}`}`}
        <span className="block">{timingNames[medicine.food_timing]}</span>
      </p>
      <div>
        <p>
          {formatDate(medicine.since)} to{" "}
          {medicine.until ? formatDate(medicine.until) : "no end date"}
        </p>
        {share !== null && (
          <>
            <p>
              <b>
                {medicine.doses_taken} of {medicine.doses_due}
              </b>{" "}
              taken in 30 days
            </p>
            <span
              className="mt-1 block h-3 overflow-hidden rounded-full bg-hibiscus-light"
              aria-hidden
            >
              <motion.span
                className="block h-full rounded-full bg-leaf-bright"
                initial={{ width: 0 }}
                animate={{ width: `${share * 100}%` }}
                transition={{ duration: 1 }}
              />
            </span>
          </>
        )}
      </div>
    </li>
  );
}

function RecordForm({
  patientId,
  onSaved,
}: {
  patientId: string;
  onSaved: () => Promise<unknown>;
}) {
  const [kind, setKind] = useState<RecordKind>("lab_report");
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData(form);
    body.set("kind", kind);
    setIsSaving(true);
    setProblem("");
    try {
      await api.sendForm(`/patients/${patientId}/records`, body);
      form.reset();
      await onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsSaving(false);
  }

  return (
    <details className="no-print mt-4 rounded-3xl bg-sky-light p-4">
      <summary className="min-h-11 content-center text-xl font-bold">Add a report or scan</summary>
      <form onSubmit={save} className="mt-3 space-y-3">
        <Choices label="What is it?" options={recordKinds} value={kind} onChange={setKind} />
        <Field
          id="record-title"
          name="title"
          label="Name"
          maxLength={80}
          required
          placeholder="Blood test"
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Field id="record-hospital" name="hospital" label="Hospital or lab" maxLength={120} />
          <Field id="record-day" name="taken_on" type="date" label="Date on it" required />
        </div>
        <Field
          id="record-file"
          name="file"
          type="file"
          accept="image/jpeg,image/png,application/pdf"
          label="Photo or PDF, up to 4 MB"
          required
        />
        {problem && <ErrorNote message={problem} />}
        <Button type="submit" disabled={isSaving}>
          {isSaving ? "Saving…" : "Add to the passport"}
        </Button>
      </form>
    </details>
  );
}

export function PassportView({ patientId }: { patientId: string }) {
  const { data: passport, error, mutate } = useApi<Passport>(`/patients/${patientId}/passport`);
  const { user } = useSession();
  const [problem, setProblem] = useState("");
  if (error) return <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />;
  if (!passport) return <Loading text="Opening the passport" />;

  const { profile } = passport;
  const current = passport.medicines.filter((medicine) => medicine.is_current);
  const past = passport.medicines.filter((medicine) => !medicine.is_current);

  async function openFile(path: string) {
    setProblem("");
    const tab = window.open("", "_blank");
    try {
      const url = URL.createObjectURL(await api.file(path));
      if (tab) tab.location.href = url;
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (failure) {
      tab?.close();
      setProblem(messageOf(failure));
    }
  }

  async function saveCopy() {
    setProblem("");
    try {
      const blob = await api.file(`/patients/${patientId}/passport/fhir`);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "health-passport.fhir.json";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  return (
    <div className="space-y-6 text-ink">
      {problem && <ErrorNote message={problem} />}
      <section className="overflow-hidden rounded-[2rem] bg-[#fff8e6]">
        <div className="flex flex-wrap items-center justify-between gap-3 bg-ink px-6 py-3 text-white">
          <p className="font-display text-2xl font-extrabold tracking-wide">Health passport</p>
          <div className="no-print flex flex-wrap gap-2">
            <Button color="marigold" onClick={() => window.print()}>
              <Icon name="print" />
              Print
            </Button>
            <Button color="white" onClick={saveCopy}>
              <Icon name="file" />
              Copy for hospital software
            </Button>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-6 p-6 md:grid-cols-[1.4fr_1fr]">
          <div>
            <h2 className="text-5xl">{passport.patient_name}</h2>
            <p className="mt-1 text-xl">
              Blood group <b>{profile.blood_group || "not written"}</b>
              {profile.birth_date &&
                `, born ${formatDate(profile.birth_date)} ${profile.birth_date.slice(0, 4)}`}
            </p>
            <dl className="mt-4 space-y-3">
              <Facts label="Allergies" values={profile.allergies} isAlert />
              <Facts label="Conditions" values={profile.conditions} />
            </dl>
            {passport.latest_readings.map((reading) => (
              <p key={reading.id} className="mt-3">
                <b>
                  {reading.kind === "blood_pressure"
                    ? `BP ${reading.systolic}/${reading.diastolic}`
                    : `Sugar ${reading.sugar_mg_dl} mg/dL`}
                </b>{" "}
                on {formatDate(reading.measured_at)}
              </p>
            ))}
          </div>
          <div>
            <h3 className="text-2xl">Hospitals and clinics</h3>
            <ul className="mt-3 flex flex-wrap gap-3">
              {passport.hospitals.map((hospital, index) => (
                <Stamp key={hospital} hospital={hospital} index={index} />
              ))}
              {passport.hospitals.length === 0 && <li>None yet.</li>}
            </ul>
          </div>
        </div>
      </section>

      {passport.flags.length > 0 && (
        <section>
          <h2 className="mb-3 text-4xl text-white">Mixing cautions across hospitals</h2>
          <SafetyFlags flags={passport.flags} />
        </section>
      )}

      <section className="rounded-[2rem] bg-white p-6">
        <h2 className="text-4xl">Taking now</h2>
        <p>What was prescribed, and what was really taken.</p>
        <ul className="divide-y-2 divide-ink/10">
          {current.map((medicine) => (
            <MedicineRow key={medicine.id} medicine={medicine} />
          ))}
        </ul>
        {current.length === 0 && <p className="mt-2">Nothing at the moment.</p>}
        {past.length > 0 && (
          <details className="mt-2">
            <summary className="min-h-11 content-center font-bold">
              Finished or stopped ({past.length})
            </summary>
            <ul className="divide-y-2 divide-ink/10">
              {past.map((medicine) => (
                <MedicineRow key={medicine.id} medicine={medicine} />
              ))}
            </ul>
          </details>
        )}
      </section>

      <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-2">
        <section className="rounded-[2rem] bg-white p-6">
          <h2 className="text-3xl">Prescriptions</h2>
          <ul className="divide-y-2 divide-ink/10">
            {passport.papers.map((paper) => (
              <li key={paper.id} className="py-3">
                <b>{paper.reason || "Paper"}</b>
                <p>
                  {[paper.doctor_name, paper.hospital, formatDate(paper.created_at)]
                    .filter(Boolean)
                    .join(", ")}
                </p>
                {paper.status === "needs_doctor" && (
                  <p className="font-bold text-hibiscus">Waiting for a doctor</p>
                )}
                {paper.decision_note && <p>Doctor’s reason: {paper.decision_note}</p>}
                {paper.has_file && (
                  <Button
                    color="plain"
                    className="px-0"
                    onClick={() => openFile(`/patients/${patientId}/papers/${paper.id}/file`)}
                  >
                    Open the paper
                  </Button>
                )}
              </li>
            ))}
            {passport.papers.length === 0 && <li>None yet.</li>}
          </ul>
        </section>
        <section className="rounded-[2rem] bg-white p-6">
          <h2 className="text-3xl">Reports and scans</h2>
          <RecordList
            records={passport.records}
            onOpen={(id) => openFile(`/patients/${patientId}/records/${id}/file`)}
          />
          {user?.role !== "family" && <RecordForm patientId={patientId} onSaved={mutate} />}
        </section>
      </div>
    </div>
  );
}

function RecordList({
  records,
  onOpen,
}: {
  records: HealthRecord[];
  onOpen: (id: string) => void;
}) {
  if (records.length === 0) return <p>None yet.</p>;
  return (
    <ul className="divide-y-2 divide-ink/10">
      {records.map((record) => (
        <li key={record.id} className="flex items-center justify-between gap-3 py-3">
          <span>
            <b className="block">{record.title}</b>
            {[recordKindNames[record.kind], record.hospital, formatDate(record.taken_on)]
              .filter(Boolean)
              .join(", ")}
          </span>
          <Button color="quiet" onClick={() => onOpen(record.id)}>
            Open
          </Button>
        </li>
      ))}
    </ul>
  );
}
