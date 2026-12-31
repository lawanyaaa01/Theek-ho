"use client";

import { animate, motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type FormEvent, Suspense, useEffect, useRef, useState } from "react";
import { DoseQuilt, QuiltKey } from "@/components/dose-quilt";
import { Button, ErrorNote, Field, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { api, messageOf } from "@/lib/api";
import { formatDay, formatTime, relativeDay } from "@/lib/format";
import { useSession } from "@/lib/session";
import type { NewPatient, PatientCard } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const RING_LENGTH = 2 * Math.PI * 42;

function TakenRing({ taken, due }: { taken: number; due: number }) {
  const share = due === 0 ? 0 : taken / due;
  const number = useRef<HTMLSpanElement>(null);
  const wantsLessMotion = useReducedMotion();

  useEffect(() => {
    if (wantsLessMotion) return;
    const counter = animate(0, taken, {
      duration: 1.1,
      onUpdate: (value) => {
        if (number.current) number.current.textContent = String(Math.round(value));
      },
    });
    return () => counter.stop();
  }, [taken, wantsLessMotion]);

  return (
    <div className="relative size-32 shrink-0">
      <svg
        viewBox="0 0 100 100"
        className="size-full -rotate-90"
        fill="none"
        strokeWidth="13"
        aria-hidden
      >
        <circle cx="50" cy="50" r="42" stroke="#ffd9e5" />
        <motion.circle
          cx="50"
          cy="50"
          r="42"
          stroke="#35b56a"
          strokeLinecap="round"
          strokeDasharray={RING_LENGTH}
          initial={{ strokeDashoffset: RING_LENGTH }}
          animate={{ strokeDashoffset: RING_LENGTH * (1 - share) }}
          transition={{ duration: 1.1, ease: "easeOut" }}
        />
      </svg>
      <p className="absolute inset-0 grid place-content-center text-center leading-none">
        <span ref={number} className="font-display text-4xl font-extrabold leading-none">
          {taken}
        </span>
        <span>of {due}</span>
      </p>
    </div>
  );
}

function PatientRow({ patient, index }: { patient: PatientCard; index: number }) {
  const needsHelp = patient.needs_attention.length > 0;
  return (
    <motion.li
      initial={{ opacity: 0, y: 50 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.12, type: "spring", stiffness: 120, damping: 16 }}
    >
      <Link
        href={`/care/${patient.id}`}
        className="grid grid-cols-1 items-center gap-6 rounded-[2rem] bg-white p-6 text-ink transition hover:scale-[1.01] md:grid-cols-[auto_1.2fr_1.4fr]"
      >
        <TakenRing taken={patient.doses_taken} due={patient.doses_due} />
        <div>
          <h2 className="flex items-center gap-3 text-4xl">
            {patient.name}
            {needsHelp && (
              <span aria-hidden className="relative grid size-5 place-items-center">
                <span className="animate-ripple absolute size-4 rounded-full bg-hibiscus" />
                <span className="relative size-4 rounded-full bg-hibiscus" />
              </span>
            )}
          </h2>
          <p>{patient.reason}</p>
          {patient.next_visit && (
            <p>
              {patient.next_visit.title} {relativeDay(patient.next_visit.starts_at)},{" "}
              {formatTime(patient.next_visit.starts_at)}
            </p>
          )}
          <ul className="mt-3 flex flex-wrap gap-2">
            {patient.needs_attention.map((reason) => (
              <li key={reason} className="rounded-xl bg-marigold px-3 py-1 font-bold">
                {reason}
              </li>
            ))}
            {!needsHelp && (
              <li className="rounded-xl bg-leaf-light px-3 py-1 font-bold">On track</li>
            )}
          </ul>
        </div>
        <DoseQuilt grid={patient.grid} />
      </Link>
    </motion.li>
  );
}

function AddPatient({ onAdded }: { onAdded: () => void }) {
  const codeFromLink = useSearchParams().get("code") ?? "";
  const [problem, setProblem] = useState("");
  async function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setProblem("");
    try {
      await api.post("/care/invites/accept", { code: new FormData(form).get("code") });
      form.reset();
      onAdded();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }
  return (
    <form onSubmit={accept} className="rounded-[2rem] bg-marigold p-6 text-ink">
      <h2 className="text-3xl">Add a patient</h2>
      <p>
        Scan their code with your phone camera, or type it. They make it under More, Who can see
        this.
      </p>
      <div className="mt-3 flex max-w-md items-end gap-2">
        <div className="flex-1">
          <Field
            id="code"
            name="code"
            label="Their code"
            required
            maxLength={12}
            autoComplete="off"
            defaultValue={codeFromLink}
          />
        </div>
        <Button type="submit" className="min-h-13">
          Add
        </Button>
      </div>
      {problem && (
        <p role="alert" className="mt-2 font-bold">
          {problem}
        </p>
      )}
    </form>
  );
}

/** For someone without a phone or an account. The slip lets them take over later. */
function RegisterPatient({ onAdded }: { onAdded: () => void }) {
  const [slip, setSlip] = useState<NewPatient>();
  const [problem, setProblem] = useState("");

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setProblem("");
    try {
      setSlip(await api.post<NewPatient>("/care/patients", Object.fromEntries(new FormData(form))));
      form.reset();
      onAdded();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <form onSubmit={register} className="space-y-3 rounded-[2rem] bg-white p-6 text-ink">
      <h2 className="text-3xl">New to the app?</h2>
      <p>Start their page now. They get a code to take home and use whenever they are ready.</p>
      <Field id="full_name" name="full_name" label="Patient’s name" maxLength={80} required />
      <Field id="patient-phone" name="phone" type="tel" label="Phone (optional)" />
      {problem && <ErrorNote message={problem} />}
      <Button type="submit">Start their page</Button>
      {slip && (
        <motion.div
          role="status"
          initial={{ scale: 0.8 }}
          animate={{ scale: 1 }}
          className="rounded-3xl border-4 border-dashed border-ink p-4 text-center"
        >
          <p>
            For <b>{slip.full_name}</b>. Write this on their discharge paper:
          </p>
          <p className="font-display text-4xl font-extrabold tracking-[0.12em]">
            {slip.claim_code}
          </p>
          <p>
            Make an account at {window.location.host}, and type this code. Works until{" "}
            {formatDay(slip.expires_at)}.
          </p>
          <Link
            href={`/care/${slip.patient_id}`}
            className="mt-2 inline-block font-bold underline underline-offset-4"
          >
            Open their page
          </Link>
        </motion.div>
      )}
    </form>
  );
}

export default function CarePage() {
  const { user } = useSession();
  const {
    data: patients,
    error,
    mutate,
  } = useApi<PatientCard[]>("/care/patients", {
    refreshInterval: 60_000,
  });
  const waiting = patients?.filter((patient) => patient.needs_attention.length > 0).length ?? 0;

  return (
    <Room color="bg-teal text-white">
      <Wide>
        <PageTitle
          title={user?.role === "family" ? "Your people" : "Your patients"}
          text={
            patients &&
            (patients.length === 0
              ? "Nobody here yet. Ask them for their code."
              : waiting === 0
                ? "Everyone is on track this week."
                : `${waiting} of ${patients.length} could use a call. They are at the top.`)
          }
        />
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!patients && !error && <Loading />}
        <ul className="space-y-5">
          {patients?.map((patient, index) => (
            <PatientRow key={patient.id} patient={patient} index={index} />
          ))}
        </ul>
        {patients && patients.length > 0 && (
          <div className="mt-4">
            <QuiltKey />
          </div>
        )}
        {patients && (
          <div className="mt-6 grid grid-cols-1 items-start gap-5 md:grid-cols-2">
            <Suspense>
              <AddPatient onAdded={() => mutate()} />
            </Suspense>
            {user?.role !== "family" && <RegisterPatient onAdded={() => mutate()} />}
          </div>
        )}
      </Wide>
    </Room>
  );
}
