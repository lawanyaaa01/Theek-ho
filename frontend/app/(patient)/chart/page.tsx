"use client";

import {
  Button,
  ButtonLink,
  ErrorNote,
  Loading,
  PageTitle,
  Room,
  Wide,
} from "@/components/ui/basics";
import { Icon, SlotIcon } from "@/components/ui/icons";
import { messageOf } from "@/lib/api";
import { clockTime, formatDay, indianDay, mealWords } from "@/lib/format";
import { useSession } from "@/lib/session";
import { site } from "@/lib/site";
import type { Medicine, Profile, Slot } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const SLOTS: Slot[] = ["morning", "noon", "night"];
const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface Line {
  key: string;
  medicine: Medicine;
  slot: Slot;
  time: string;
}

/** One line for each time a medicine is taken, in the order of the day. */
function toLines(medicines: Medicine[]): Line[] {
  return medicines
    .flatMap((medicine) =>
      SLOTS.filter((slot) => medicine[slot] > 0).map((slot, index) => ({
        key: `${medicine.id}-${slot}`,
        medicine,
        slot,
        time: medicine.times[index] ?? "",
      })),
    )
    .toSorted((a, b) => a.time.localeCompare(b.time));
}

export default function ChartPage() {
  const { user } = useSession();
  const { data: medicines, error } = useApi<Medicine[]>("/medicines");
  const { data: profile } = useApi<Profile>("/patients/me/profile");
  const today = indianDay(new Date());
  const current = medicines?.filter((medicine) => !medicine.ends_on || medicine.ends_on >= today);

  const lines = current && toLines(current);

  return (
    <Room color="bg-marigold">
      <Wide>
        <div className="no-print flex flex-wrap items-end justify-between gap-3">
          <PageTitle title="Fridge chart" text="Print it. Tick a box each time. No phone needed." />
          <Button className="mb-6" onClick={() => window.print()}>
            <Icon name="print" />
            Print
          </Button>
        </div>
        {error && <ErrorNote message={messageOf(error)} />}
        {!lines && !error && <Loading />}
        {lines?.length === 0 && (
          <section className="rounded-[2rem] bg-white p-6">
            <h2 className="text-3xl">Nothing to print yet</h2>
            <p className="my-3">Add your medicines, and the week fills itself in.</p>
            <ButtonLink href="/medicines">Add a medicine</ButtonLink>
          </section>
        )}
        {lines && lines.length > 0 && (
          <section className="overflow-x-auto rounded-[2rem] bg-white p-6">
            <h2 className="text-4xl">{user?.full_name}</h2>
            {profile && profile.allergies.length > 0 && (
              <p className="text-xl font-bold text-hibiscus">
                Allergies: {profile.allergies.join(", ")}
              </p>
            )}
            <table className="mt-4 w-full min-w-[40rem] border-collapse text-left">
              <thead>
                <tr className="border-b-4 border-ink">
                  <th className="p-2">When</th>
                  <th className="p-2">Medicine</th>
                  {WEEK.map((day) => (
                    <th key={day} className="p-1 text-center">
                      {day}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {lines.map(({ key, medicine, slot, time }) => (
                  <tr key={key} className="break-inside-avoid border-b-2 border-ink/30">
                    <td className="p-2">
                      <span className="flex items-center gap-2">
                        <SlotIcon slot={slot} />
                        <span>
                          <b className="block text-xl">{clockTime(time)}</b>
                          {mealWords(slot, medicine.food_timing)}
                        </span>
                      </span>
                    </td>
                    <td className="p-2">
                      <b className="block text-xl">
                        {medicine.name} {medicine.strength}
                      </b>
                      {medicine[slot]} {medicine[slot] === 1 ? "tablet" : "tablets"}
                      {medicine.ends_on && `, until ${formatDay(medicine.ends_on)}`}
                    </td>
                    {WEEK.map((day) => (
                      <td key={day} className="p-1">
                        <span className="mx-auto block size-9 rounded-lg border-3 border-ink" />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-4">
              Missed one? Do not take double. Follow your paper or ask your pharmacist. In an
              emergency call <b>{site.emergencyNumber}</b>
              {profile?.emergency_name &&
                `, then ${profile.emergency_name} ${profile.emergency_phone}`}
              .
            </p>
          </section>
        )}
      </Wide>
    </Room>
  );
}
