"use client";

import { ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { NextVisitCard, UnconfirmedVisitCard } from "@/components/visit-actions";
import { VisitForm } from "@/components/visit-form";
import { VisitRoad } from "@/components/visit-road";
import { messageOf } from "@/lib/api";
import type { Visit } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function AppointmentsPage() {
  const { data: visits, error, mutate } = useApi<Visit[]>("/visits");
  const next = visits?.find((visit) => !visit.is_done && !visit.is_unconfirmed);

  return (
    <Room color="bg-sky">
      <Wide>
        <PageTitle title="Appointments" text="Your road back to feeling well." />
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!visits && !error && <Loading />}
        {visits && (
          <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-2 lg:grid-rows-[auto_1fr]">
            <div className="space-y-6 lg:col-start-2">
              {visits
                .filter((visit) => visit.is_unconfirmed)
                .map((visit) => (
                  <UnconfirmedVisitCard key={visit.id} visit={visit} onChange={mutate} />
                ))}
              {next && <NextVisitCard key={next.id} visit={next} onChange={mutate} />}
            </div>
            <VisitRoad visits={visits} />
            <div className="lg:col-start-2">
              <VisitForm path="/visits" onSaved={() => mutate()} />
            </div>
          </div>
        )}
      </Wide>
    </Room>
  );
}
