"use client";

/** Cards for one appointment: the next one with its reminders, or a past one nobody confirmed. */

import { motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { downloadCalendarFile } from "@/lib/calendar";
import {
  daysFromToday,
  formatDay,
  formatLongDay,
  formatTime,
  relativeDay,
  toIndianTime,
} from "@/lib/format";
import type { Visit } from "@/lib/types";
import { Button, ButtonLink, ErrorNote, Field } from "./ui/basics";
import { Icon } from "./ui/icons";

const THINGS_TO_PACK = ["Discharge paper", "Test reports", "All medicine strips, old ones too"];

interface VisitCardProps {
  visit: Visit;
  onChange: () => Promise<unknown>;
}

function useVisitChange({ visit, onChange }: VisitCardProps) {
  const [problem, setProblem] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  async function save(send: () => Promise<unknown>) {
    setProblem("");
    setIsSaving(true);
    try {
      await send();
      await onChange();
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsSaving(false);
  }

  const path = `/visits/${visit.id}`;
  return {
    problem,
    isSaving,
    markDone: () => save(() => api.patch(path, { is_done: true })),
    moveTo: (startsAt: string) => save(() => api.patch(path, { starts_at: startsAt })),
    remove: () => save(() => api.delete(path)),
  };
}

function NewDayForm({
  visit,
  isSaving,
  onPick,
}: {
  visit: Visit;
  isSaving: boolean;
  onPick: (startsAt: string) => void;
}) {
  function pick(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    onPick(toIndianTime(String(values.get("day")), String(values.get("time"))));
  }

  return (
    <form onSubmit={pick} className="mt-4 space-y-3">
      <p>Call the clinic first, then put the new day here.</p>
      <div className="grid grid-cols-1 gap-3 min-[430px]:grid-cols-2">
        <Field id={`day-${visit.id}`} name="day" type="date" label="New day" required />
        <Field id={`time-${visit.id}`} name="time" type="time" label="New time" required />
      </div>
      <Button type="submit" disabled={isSaving}>
        Save new day
      </Button>
    </form>
  );
}

function ReminderList({ times }: { times: string[] }) {
  if (times.length === 0) return <p>It is very soon, so no more reminders are planned.</p>;
  return (
    <ul className="mt-2 flex flex-wrap gap-2">
      {times.map((time, index) => (
        <motion.li
          key={time}
          initial={{ opacity: 0, scale: 0.6 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.3 + index * 0.15, type: "spring" }}
          className="flex items-center gap-2 rounded-2xl bg-white px-3 py-2"
        >
          <span className="animate-bell text-hibiscus">
            <Icon name="bell" />
          </span>
          <span className="leading-tight">
            <b className="block">{formatDay(time)}</b>
            {formatTime(time)}
          </span>
        </motion.li>
      ))}
    </ul>
  );
}

export function NextVisitCard(props: VisitCardProps) {
  const { visit } = props;
  const { problem, isSaving, markDone, moveTo, remove } = useVisitChange(props);

  return (
    <section className="rounded-[2rem] bg-marigold p-6">
      <h2 className="text-4xl">
        {visit.title} {relativeDay(visit.starts_at)}
      </h2>
      <p className="text-xl">
        {formatLongDay(visit.starts_at)}, {formatTime(visit.starts_at)}
        {visit.place && `, ${visit.place}`}
      </p>

      <h3 className="mt-5 text-2xl">We will remind you</h3>
      <ReminderList times={visit.next_reminders} />
      <Button color="white" className="mt-3" onClick={() => downloadCalendarFile(visit)}>
        <Icon name="visits" />
        Add to my phone calendar
      </Button>

      <h3 className="mt-6 text-2xl">Pack these</h3>
      <ul>
        {THINGS_TO_PACK.map((thing) => (
          <li key={thing}>
            <label className="flex min-h-12 items-center gap-3 has-checked:line-through">
              <input type="checkbox" className="size-6 accent-leaf" />
              {thing}
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap gap-2">
        <ButtonLink href="/summary">Prepare doctor summary</ButtonLink>
        {daysFromToday(visit.starts_at) === 0 && (
          <Button color="white" disabled={isSaving} onClick={markDone}>
            <Icon name="check" />I went
          </Button>
        )}
      </div>

      <details className="mt-4">
        <summary className="min-h-12 cursor-pointer py-3 font-bold underline underline-offset-4">
          Change the day or remove
        </summary>
        <NewDayForm visit={visit} isSaving={isSaving} onPick={moveTo} />
        <Button color="plain" className="mt-2" disabled={isSaving} onClick={remove}>
          Remove this appointment
        </Button>
      </details>
      {problem && <ErrorNote message={problem} />}
    </section>
  );
}

export function UnconfirmedVisitCard(props: VisitCardProps) {
  const { visit } = props;
  const { problem, isSaving, markDone, moveTo, remove } = useVisitChange(props);
  const [wasMissed, setWasMissed] = useState(false);

  return (
    <section className="rounded-[2rem] bg-hibiscus p-6 text-white">
      <h2 className="text-4xl">Did you go?</h2>
      <p className="text-xl">
        {visit.title}, {formatLongDay(visit.starts_at)}
      </p>
      {wasMissed ? (
        <>
          <NewDayForm visit={visit} isSaving={isSaving} onPick={moveTo} />
          <Button color="plain" className="mt-2 text-white" disabled={isSaving} onClick={remove}>
            It is not needed any more
          </Button>
        </>
      ) : (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button color="white" disabled={isSaving} onClick={markDone}>
            <Icon name="check" />
            Yes, I went
          </Button>
          <Button disabled={isSaving} onClick={() => setWasMissed(true)}>
            No, I missed it
          </Button>
        </div>
      )}
      {problem && <ErrorNote message={problem} />}
    </section>
  );
}
