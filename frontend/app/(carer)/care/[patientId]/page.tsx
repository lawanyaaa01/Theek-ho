"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { type FormEvent, Suspense, useState } from "react";
import { HomeChecksView } from "@/components/home-checks";
import { PaperDesk } from "@/components/paper-desk";
import { PassportView } from "@/components/passport-view";
import { ProfileForm } from "@/components/profile-form";
import { SummaryView } from "@/components/summary-view";
import { Button, ErrorNote, Field, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { VisitForm } from "@/components/visit-form";
import { api, messageOf } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { Passport, Profile, Role, Summary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

type Tab = "summary" | "passport" | "checks" | "prescription" | "profile";
const tabs: { value: Tab; label: string; roles: Role[] }[] = [
  { value: "summary", label: "Summary", roles: ["doctor", "staff", "family"] },
  { value: "passport", label: "Passport", roles: ["doctor", "staff", "family"] },
  { value: "checks", label: "BP, sugar, wound", roles: ["doctor", "staff", "family"] },
  { value: "prescription", label: "Add prescription", roles: ["doctor", "staff"] },
  { value: "profile", label: "Allergies and limits", roles: ["doctor", "staff"] },
];

function NoteForm({ patientId, onSaved }: { patientId: string; onSaved: () => void }) {
  const [problem, setProblem] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setProblem("");
    try {
      await api.post(`/patients/${patientId}/notes`, { body: new FormData(form).get("body") });
      form.reset();
      onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }
  return (
    <form onSubmit={save} className="rounded-[2rem] bg-white p-6 text-ink">
      <h2 className="text-3xl">Write a note</h2>
      <label htmlFor="note" className="block">
        The patient gets it as a message.
      </label>
      <textarea
        id="note"
        name="body"
        required
        maxLength={1000}
        rows={4}
        className="mt-3 w-full rounded-2xl border-2 border-ink/50 p-4"
      />
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" className="mt-2 w-full">
        Send note
      </Button>
    </form>
  );
}

function SummaryTab({ patientId, role }: { patientId: string; role: Role }) {
  const { data: summary, error, mutate } = useApi<Summary>(`/patients/${patientId}/summary`);
  if (error) return <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />;
  if (!summary) return <Loading />;
  return (
    <>
      <div className="no-print mb-4 text-right">
        <Button color="marigold" onClick={() => window.print()}>
          <Icon name="print" />
          Print
        </Button>
      </div>
      <SummaryView summary={summary} />
      {role !== "family" && (
        <div className="no-print mt-6 grid grid-cols-1 items-start gap-5 md:grid-cols-2">
          {role === "doctor" && <NoteForm patientId={patientId} onSaved={() => mutate()} />}
          <VisitForm path={`/patients/${patientId}/visits`} onSaved={() => mutate()} />
        </div>
      )}
    </>
  );
}

function PrescriptionTab({ patientId, role }: { patientId: string; role: Role }) {
  const { data: passport, mutate } = useApi<Passport>(`/patients/${patientId}/passport`);
  const [openId, setOpenId] = useState<string>();
  const [done, setDone] = useState("");
  const waiting = passport?.papers.filter((paper) => paper.status === "needs_doctor") ?? [];

  if (done) {
    return (
      <div className="rounded-[2rem] bg-marigold p-8 text-ink" role="status">
        <h2 className="text-4xl">{done}</h2>
        <Button className="mt-4" onClick={() => setDone("")}>
          Add another
        </Button>
      </div>
    );
  }
  return (
    <>
      {!openId && waiting.length > 0 && (
        <section className="mb-6 rounded-[2rem] bg-hibiscus p-6">
          <h2 className="text-3xl">Waiting for a doctor’s decision</h2>
          <ul>
            {waiting.map((paper) => (
              <li key={paper.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                <span className="text-xl">
                  {[paper.reason, paper.doctor_name, paper.hospital].filter(Boolean).join(", ")}
                </span>
                <Button color="white" onClick={() => setOpenId(paper.id)}>
                  {role === "doctor" ? "Look and decide" : "Open"}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <PaperDesk
        key={openId ?? "new"}
        patientId={patientId}
        openPaperId={openId}
        canDecide={role === "doctor"}
        onSaved={async ({ paper }) => {
          await mutate();
          setOpenId(undefined);
          setDone(
            paper.status === "needs_doctor"
              ? "Sent to the doctor. Nothing has started yet."
              : "Saved. The patient has the plan and the reminders now.",
          );
        }}
      />
    </>
  );
}

const limits = [
  { name: "systolic_limit", label: "Upper BP, highest", min: 80, max: 220 },
  { name: "diastolic_limit", label: "Lower BP, highest", min: 40, max: 140 },
  { name: "sugar_low_limit", label: "Sugar, lowest", min: 50, max: 150 },
  { name: "sugar_high_limit", label: "Sugar, highest", min: 100, max: 400 },
] as const;

function LimitsForm({ patientId, profile }: { patientId: string; profile: Profile }) {
  const [message, setMessage] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const body = Object.fromEntries(
      limits.map(({ name }) => [name, values.get(name) ? Number(values.get(name)) : null]),
    );
    try {
      await api.put(`/patients/${patientId}/limits`, body);
      setMessage("Saved. New readings are compared with these.");
    } catch (error) {
      setMessage(messageOf(error));
    }
  }
  return (
    <form onSubmit={save} className="mb-6 rounded-[2rem] bg-marigold p-6 text-ink">
      <h2 className="text-3xl">Limits for this patient</h2>
      <p>Leave a box empty to use the general published ranges.</p>
      <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
        {limits.map((limit) => (
          <Field
            key={limit.name}
            id={limit.name}
            name={limit.name}
            label={limit.label}
            type="number"
            min={limit.min}
            max={limit.max}
            defaultValue={profile[limit.name] ?? ""}
          />
        ))}
      </div>
      <Button type="submit" className="mt-3">
        Save limits
      </Button>
      {message && (
        <p role="status" className="mt-2 font-bold">
          {message}
        </p>
      )}
    </form>
  );
}

function ProfileTab({ patientId, role }: { patientId: string; role: Role }) {
  const { data: profile, error, mutate } = useApi<Profile>(`/patients/${patientId}/profile`);
  if (error) return <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />;
  if (!profile) return <Loading />;
  return (
    <>
      {role === "doctor" && <LimitsForm patientId={patientId} profile={profile} />}
      <ProfileForm patientId={patientId} profile={profile} onSaved={mutate} />
    </>
  );
}

function PatientRecord() {
  const { patientId } = useParams<{ patientId: string }>();
  const { user } = useSession();
  const router = useRouter();
  const wanted = useSearchParams().get("tab");
  const role = user!.role;
  const visible = tabs.filter((tab) => tab.roles.includes(role));
  const tab = visible.find((option) => option.value === wanted)?.value ?? "summary";
  const { data: summary } = useApi<Summary>(`/patients/${patientId}/summary`);

  return (
    <Room color="bg-teal text-white">
      <Wide>
        <Link
          href="/care"
          className="no-print flex min-h-12 w-fit items-center gap-2 pt-6 font-bold underline underline-offset-4"
        >
          <Icon name="back" />
          Everyone
        </Link>
        <PageTitle title={summary?.patient_name ?? "Patient"} text={summary?.reason} />
        <div
          role="tablist"
          className="no-print mb-6 flex gap-1 overflow-x-auto rounded-3xl bg-ink p-1.5"
        >
          {visible.map((option) => (
            <button
              key={option.value}
              type="button"
              role="tab"
              aria-selected={tab === option.value}
              onClick={() =>
                router.replace(`/care/${patientId}?tab=${option.value}`, { scroll: false })
              }
              className={`min-h-12 flex-1 whitespace-nowrap rounded-[1.2rem] px-4 font-bold ${
                tab === option.value ? "bg-marigold text-ink" : "hover:bg-white/15"
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
        {tab === "summary" && <SummaryTab patientId={patientId} role={role} />}
        {tab === "passport" && <PassportView patientId={patientId} />}
        {tab === "checks" && <HomeChecksView patientId={patientId} canPlan={role !== "family"} />}
        {tab === "prescription" && <PrescriptionTab patientId={patientId} role={role} />}
        {tab === "profile" && <ProfileTab patientId={patientId} role={role} />}
      </Wide>
    </Room>
  );
}

export default function PatientPage() {
  return (
    <Suspense>
      <PatientRecord />
    </Suspense>
  );
}
