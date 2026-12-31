"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { type FormEvent, Suspense, useState } from "react";
import { Toran } from "@/components/art/toran";
import { Logo } from "@/components/shell";
import { Button, ErrorNote, Field } from "@/components/ui/basics";
import { ApiError, messageOf } from "@/lib/api";
import { homeFor, useSession } from "@/lib/session";
import type { Role } from "@/lib/types";

const roles: { role: Role; label: string }[] = [
  { role: "patient", label: "I am the patient" },
  { role: "family", label: "I look after someone" },
  { role: "staff", label: "I work at a hospital or clinic" },
  { role: "doctor", label: "I am a doctor" },
  { role: "pharmacist", label: "I run a pharmacy" },
];

function SignInForm() {
  const router = useRouter();
  const { startSession } = useSession();
  const [isNew, setIsNew] = useState(useSearchParams().get("new") === "1");
  const [role, setRole] = useState<Role>("patient");
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState<{ message: string; fields: Record<string, string> }>();

  const isProfessional = ["staff", "doctor", "pharmacist"].includes(role);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    setIsBusy(true);
    setProblem(undefined);
    try {
      const path = isNew ? "/auth/register" : "/auth/login";
      const user = await startSession(path, form);
      router.push(homeFor(user.role));
    } catch (error) {
      const fields = error instanceof ApiError ? error.fields : {};
      setProblem({ message: messageOf(error), fields });
      setIsBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5 rounded-[2rem] bg-white p-6 sm:p-9">
      <h1 className="text-5xl">{isNew ? "Make an account" : "Welcome back"}</h1>
      {isNew && (
        <fieldset>
          <legend className="mb-2 font-bold">Who are you?</legend>
          <div className="grid gap-2">
            {roles.map((option) => (
              <label
                key={option.role}
                className="flex min-h-13 items-center gap-3 rounded-2xl bg-jamun-light px-4 has-checked:bg-jamun has-checked:text-white"
              >
                <input
                  type="radio"
                  name="role"
                  value={option.role}
                  className="size-5 accent-marigold"
                  checked={role === option.role}
                  onChange={() => setRole(option.role)}
                />
                <span className="font-bold">{option.label}</span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      {isNew && (
        <Field
          id="full_name"
          name="full_name"
          label="Your name"
          autoComplete="name"
          maxLength={80}
          required
          error={problem?.fields.full_name}
        />
      )}
      {isNew && role === "patient" && (
        <Field
          id="claim_code"
          name="claim_code"
          label="Code from the hospital, if you have one"
          maxLength={12}
          autoComplete="off"
          error={problem?.fields.claim_code}
        />
      )}
      {isNew && isProfessional && (
        <>
          <Field
            id="workplace"
            name="workplace"
            label={role === "pharmacist" ? "Pharmacy name" : "Hospital or clinic"}
            maxLength={120}
            required
            error={problem?.fields.workplace}
          />
          <Field
            id="licence_number"
            name="licence_number"
            label={role === "staff" ? "Staff number" : "Registration number"}
            maxLength={40}
            required
            error={problem?.fields.licence_number}
          />
          <p>We check this before you can see any patient.</p>
        </>
      )}
      <Field
        id="email"
        name="email"
        type="email"
        label="Email"
        autoComplete="email"
        required
        error={problem?.fields.email}
      />
      <Field
        id="password"
        name="password"
        type="password"
        label={isNew ? "Password, 8 letters or more" : "Password"}
        autoComplete={isNew ? "new-password" : "current-password"}
        minLength={isNew ? 8 : 1}
        required
        error={problem?.fields.password}
      />
      {problem && <ErrorNote message={problem.message} />}
      <Button type="submit" disabled={isBusy} className="min-h-14 w-full text-xl">
        {isBusy ? "One moment…" : isNew ? "Make my account" : "Sign in"}
      </Button>
      <Button
        color="plain"
        className="w-full"
        onClick={() => {
          setIsNew(!isNew);
          setProblem(undefined);
        }}
      >
        {isNew ? "I already have an account" : "I am new here"}
      </Button>
    </form>
  );
}

export default function SignInPage() {
  return (
    <main className="min-h-dvh bg-jamun pb-16">
      <Toran />
      <div className="mx-auto max-w-lg px-5">
        <Link href="/" className="mb-6 mt-4 inline-block text-white">
          <Logo />
        </Link>
        <Suspense>
          <SignInForm />
        </Suspense>
      </div>
    </main>
  );
}
