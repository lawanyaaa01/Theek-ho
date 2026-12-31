"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Auto } from "@/components/art/auto";
import { Sky, partOfDay } from "@/components/art/sky";
import { Toran } from "@/components/art/toran";
import { DoseCard } from "@/components/dose-card";
import { PredictionPanel } from "@/components/prediction";
import { PushPrompt } from "@/components/push-prompt";
import { ButtonLink, ErrorNote, Loading, Room, Wide } from "@/components/ui/basics";
import { Icon, type IconName, SlotIcon } from "@/components/ui/icons";
import { UnconfirmedVisitCard } from "@/components/visit-actions";
import { api, messageOf } from "@/lib/api";
import { formatLongDay, formatTime, mealWords, relativeDay } from "@/lib/format";
import { useSession } from "@/lib/session";
import { site } from "@/lib/site";
import type { CheckKind, Day, Dose, HomeChecks, Slot, Visit } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const SLOTS: Slot[] = ["morning", "noon", "night"];
const greetings = {
  morning: "Good morning",
  afternoon: "Good afternoon",
  evening: "Good evening",
  night: "Good evening",
};

/** Doses for the same minute sit together, in the order of the day. */
function groupByTime(doses: Dose[]): [string, Dose[]][] {
  const groups = new Map<string, Dose[]>();
  for (const dose of doses) groups.set(dose.due_at, [...(groups.get(dose.due_at) ?? []), dose]);
  return [...groups];
}

function ChecksDue() {
  const { data } = useApi<HomeChecks>("/patients/me/home-checks");
  const due = data?.tasks.filter((task) => task.is_due) ?? [];
  if (due.length === 0) return null;
  return (
    <Link href="/track" className="block rounded-[2rem] bg-tangerine p-6">
      <h2 className="text-3xl">Also today</h2>
      <ul className="mt-1 text-xl">
        {due.map((task) => (
          <li key={task.id} className="flex items-center gap-2">
            <Icon name={checkIcons[task.kind]} className="animate-bell size-7" />
            {task.title}
          </li>
        ))}
      </ul>
    </Link>
  );
}

const checkIcons: Record<CheckKind, IconName> = {
  blood_pressure: "heart",
  blood_sugar: "drop",
  dressing: "bandage",
};

const shortcuts: { href: string; label: string; icon: IconName; color: string }[] = [
  { href: "/pharmacy", label: "Pharmacy", icon: "shop", color: "bg-leaf text-white" },
  { href: "/passport", label: "Passport", icon: "passport", color: "bg-teal text-white" },
  { href: "/safety", label: "Side effects", icon: "safety", color: "bg-hibiscus text-white" },
];

function Shortcuts() {
  return (
    <ul className="grid grid-cols-3 gap-3">
      {shortcuts.map((shortcut) => (
        <li key={shortcut.href}>
          <Link
            href={shortcut.href}
            className={`flex min-h-24 flex-col items-center justify-center gap-1 rounded-3xl p-2 text-center font-bold leading-tight transition hover:-rotate-2 hover:scale-105 ${shortcut.color}`}
          >
            <Icon name={shortcut.icon} className="size-9" />
            {shortcut.label}
          </Link>
        </li>
      ))}
    </ul>
  );
}

function indianHour(): number {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(new Date());
  const read = (type: string) => Number(parts.find((part) => part.type === type)?.value);
  return read("hour") + read("minute") / 60;
}

function useIndianHour(): number {
  const [hour, setHour] = useState(indianHour);
  useEffect(() => {
    const timer = setInterval(() => setHour(indianHour()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return hour;
}

function NextVisit({ visit }: { visit: Visit }) {
  return (
    <Link href="/visits" className="block overflow-hidden rounded-[2rem] bg-sky p-6">
      <h2 className="text-3xl">
        {visit.title} {relativeDay(visit.starts_at)}
      </h2>
      <p>
        {formatLongDay(visit.starts_at)}, {formatTime(visit.starts_at)}
      </p>
      {visit.next_reminders[0] && (
        <p className="mt-2 flex items-center gap-2 font-bold">
          <Icon name="bell" />
          Next reminder {relativeDay(visit.next_reminders[0])},{" "}
          {formatTime(visit.next_reminders[0])}
        </p>
      )}
      <span className="relative mt-4 block h-16 border-b-4 border-dashed border-ink">
        <Auto className="animate-bob absolute -bottom-2 left-4 w-24 [animation-duration:0.5s] [--tilt:0deg]" />
      </span>
    </Link>
  );
}

export default function TodayPage() {
  const hour = useIndianHour();
  const { user } = useSession();
  const { data: day, error, mutate } = useApi<Day>("/doses", { refreshInterval: 60_000 });
  const { data: visits = [], mutate: reloadVisits } = useApi<Visit[]>("/visits");
  const [problem, setProblem] = useState("");

  const doses = day?.doses ?? [];
  const taken = doses.filter((dose) => dose.status === "taken").length;
  const nextVisit = visits.find((visit) => !visit.is_done && !visit.is_unconfirmed);
  const unconfirmedVisit = visits.find((visit) => visit.is_unconfirmed);
  const openSlots = SLOTS.filter((slot) =>
    doses.some((dose) => dose.slot === slot && ["upcoming", "due"].includes(dose.status)),
  );

  async function answer(dose: Dose, status: "taken" | "skipped" | null) {
    const path = `/doses/${dose.medicine_id}/${dose.due_on}/${dose.slot}`;
    setProblem("");
    try {
      const updated = status ? await api.put<Day>(path, { status }) : await api.delete<Day>(path);
      await mutate(updated, { revalidate: false });
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  return (
    <Room color="bg-marigold-light">
      <title>{`Today, ${site.name}`}</title>
      <Sky hour={hour}>
        <Toran />
        <Wide className="pb-40 pt-24 text-center sm:pt-28">
          <h1 className="text-[min(3rem,14vw)] sm:text-6xl">
            {greetings[partOfDay(hour)]}, {user?.full_name.split(" ")[0]}
          </h1>
          {day && (
            <p className="mt-2 text-xl">
              {formatLongDay(day.day)}
              {day.day_number && `, day ${day.day_number} at home`}
            </p>
          )}
        </Wide>
      </Sky>

      <Wide className="relative -mt-20 grid grid-cols-1 items-start gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-6">
          {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
          {problem && <ErrorNote message={problem} />}
          {!day && !error && <Loading text="Getting your medicines" />}
          {day && doses.length === 0 && (
            <section className="rounded-[2rem] bg-white p-7">
              <h2 className="text-4xl">No doses today</h2>
              <p className="mt-2">
                Add your prescription or discharge paper and we will fill this page for you.
              </p>
              <div className="mt-5 flex flex-wrap gap-3">
                <ButtonLink href="/paper">Add my paper</ButtonLink>
                <ButtonLink href="/medicines" color="marigold">
                  Type a medicine
                </ButtonLink>
              </div>
            </section>
          )}
          {doses.length > 0 && (
            <div className="rounded-[2rem] bg-marigold p-5 sm:p-7">
              <h2 className="text-4xl">
                {taken} of {doses.length} doses taken
              </h2>
              {groupByTime(doses).map(([dueAt, group]) => (
                <section key={dueAt} className="mt-6">
                  <h3 className="mb-3 flex items-center gap-2 text-2xl">
                    <SlotIcon slot={group[0]!.slot} />
                    {formatTime(dueAt)},{" "}
                    {mealWords(group[0]!.slot, group[0]!.food_timing).toLowerCase()}
                  </h3>
                  <ul className="space-y-3">
                    {group.map((dose) => (
                      <DoseCard key={dose.medicine_id} dose={dose} onAnswer={answer} />
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </div>
        <div className="space-y-6">
          <Shortcuts />
          <ChecksDue />
          <PushPrompt />
          {unconfirmedVisit && (
            <UnconfirmedVisitCard
              key={unconfirmedVisit.id}
              visit={unconfirmedVisit}
              onChange={reloadVisits}
            />
          )}
          <PredictionPanel slots={openSlots.length > 0 ? openSlots : SLOTS} />
          {nextVisit && <NextVisit visit={nextVisit} />}
        </div>
      </Wide>
    </Room>
  );
}
