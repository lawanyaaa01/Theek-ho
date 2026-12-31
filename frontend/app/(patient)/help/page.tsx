"use client";

import { PageTitle, Room, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { site } from "@/lib/site";
import type { Paper } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const EMERGENCY_SIGNS = [
  "Trouble breathing",
  "Chest pain",
  "Swollen face, lips, tongue or throat",
  "Fainting, or hard to wake up",
  "Bleeding that does not stop",
];

export default function HelpPage() {
  const { data: paper } = useApi<Paper | null>("/patients/me/papers/latest");
  return (
    <Room color="bg-hibiscus text-white">
      <Wide className="max-w-3xl">
        <PageTitle title="Get help" />
        <a
          href={`tel:${site.emergencyNumber}`}
          className="relative flex min-h-40 items-center justify-center gap-5 rounded-[2.5rem] bg-white font-display text-6xl font-extrabold text-hibiscus sm:text-7xl"
        >
          <span aria-hidden className="relative grid size-20 place-items-center">
            <span className="animate-ripple absolute inset-2 rounded-full bg-hibiscus" />
            <span className="relative grid size-16 place-items-center rounded-full bg-hibiscus text-white">
              <Icon name="phone" className="size-9" />
            </span>
          </span>
          Call {site.emergencyNumber}
        </a>
        <section className="mt-6 rounded-[2rem] bg-ink p-6">
          <h2 className="text-3xl">Call right away if you have</h2>
          <ul className="mt-3 space-y-2 text-xl">
            {EMERGENCY_SIGNS.map((sign) => (
              <li key={sign} className="flex items-center gap-3">
                <span aria-hidden className="size-3 shrink-0 rounded-full bg-marigold" />
                {sign}
              </li>
            ))}
          </ul>
        </section>
        {paper && paper.warning_signs.length > 0 && (
          <section className="mt-6 rounded-[2rem] bg-marigold p-6 text-ink">
            <h2 className="text-3xl">Your own paper also says to watch for</h2>
            <ul className="mt-3 list-disc space-y-1 pl-6 text-xl">
              {paper.warning_signs.map((sign) => (
                <li key={sign}>{sign}</li>
              ))}
            </ul>
            <p className="mt-3">The hospital’s number is on your discharge paper.</p>
          </section>
        )}
        <p className="mt-6 text-xl">Not sure? Call. This app cannot tell you what is wrong.</p>
      </Wide>
    </Room>
  );
}
