"use client";

import { useParams } from "next/navigation";
import { ErrorNote, Loading } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { messageOf } from "@/lib/api";
import { site } from "@/lib/site";
import type { EmergencyCard } from "@/lib/types";
import { useApi } from "@/lib/use-api";

function Row({ label, values, isAlert }: { label: string; values: string[]; isAlert?: boolean }) {
  return (
    <section className={`rounded-3xl p-5 ${isAlert ? "bg-hibiscus text-white" : "bg-white"}`}>
      <h2 className="text-2xl">{label}</h2>
      <ul className="text-2xl font-bold">
        {values.map((value) => (
          <li key={value}>{value}</li>
        ))}
        {values.length === 0 && <li className="font-normal">Not written down</li>}
      </ul>
    </section>
  );
}

export default function EmergencyPage() {
  const { token } = useParams<{ token: string }>();
  const { data: card, error } = useApi<EmergencyCard>(`/emergency-card/${token}`);
  return (
    <main className="min-h-dvh bg-marigold p-4">
      <meta name="robots" content="noindex" />
      <title>{`Emergency card, ${site.name}`}</title>
      <div className="mx-auto max-w-xl space-y-3">
        <a
          href={`tel:${site.emergencyNumber}`}
          className="flex min-h-16 items-center justify-center gap-3 rounded-3xl bg-ink text-2xl font-bold text-white"
        >
          <Icon name="phone" />
          Call {site.emergencyNumber}
        </a>
        {error && <ErrorNote message={messageOf(error)} />}
        {!card && !error && <Loading text="Opening the emergency card" />}
        {card && (
          <>
            <section className="rounded-3xl bg-white p-5">
              <h1 className="text-5xl">{card.name}</h1>
              <p className="text-2xl">
                {card.age !== null && `${card.age} years. `}Blood group{" "}
                <b>{card.blood_group || "not written down"}</b>
              </p>
            </section>
            <Row label="Allergies" values={card.allergies} isAlert />
            <Row label="Conditions" values={card.conditions} />
            <Row label="Takes now" values={card.medicines} />
            {card.emergency_phone && (
              <a
                href={`tel:${card.emergency_phone}`}
                className="flex min-h-16 items-center justify-center gap-3 rounded-3xl bg-leaf p-3 text-2xl font-bold text-white"
              >
                <Icon name="phone" />
                Call {card.emergency_name || "family"}
              </a>
            )}
            <p className="text-center">
              Written by the patient and their hospitals. Check it with what you see. The patient
              can see that this card was opened.
            </p>
          </>
        )}
      </div>
    </main>
  );
}
