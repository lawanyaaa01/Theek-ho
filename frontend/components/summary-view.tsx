"use client";

/** The one-page summary. Patients, family and doctors see the same facts. */

import type { ReactNode } from "react";
import { formatDate, formatDay, formatTime } from "@/lib/format";
import type { Summary } from "@/lib/types";
import { pairLooks } from "@/lib/verdicts";
import { DoseQuilt, QuiltKey } from "./dose-quilt";

function Part({ title, color, children }: { title: string; color: string; children: ReactNode }) {
  return (
    <section className={`break-inside-avoid rounded-[2rem] p-6 text-ink ${color}`}>
      <h2 className="mb-3 text-3xl">{title}</h2>
      {children}
    </section>
  );
}

export function SummaryView({ summary, questions }: { summary: Summary; questions?: ReactNode }) {
  return (
    <div className="space-y-5">
      <Part title="Questions for the doctor" color="bg-marigold">
        {questions ??
          (summary.questions.length > 0 ? (
            <ol className="list-decimal space-y-1 pl-6 text-xl">
              {summary.questions.map((question) => (
                <li key={question.id}>{question.body}</li>
              ))}
            </ol>
          ) : (
            <p>No questions written yet.</p>
          ))}
      </Part>

      <Part title="The last 14 days" color="bg-white">
        <DoseQuilt grid={summary.grid} />
        <div className="mt-3">
          <QuiltKey />
        </div>
        <div className="mt-5">
          <table className="w-full text-left text-[0.95rem] sm:text-lg">
            <thead>
              <tr className="border-b-2 border-ink">
                <th scope="col" className="py-2 pr-2 sm:pr-3">
                  Medicine
                </th>
                <th scope="col" className="hidden py-2 pr-3 sm:table-cell">
                  On paper
                </th>
                <th scope="col" className="py-2 pr-2 text-right sm:pr-3">
                  Taken
                </th>
                <th scope="col" className="py-2 pr-2 text-right sm:pr-3">
                  Skipped
                </th>
                <th scope="col" className="py-2 text-right">
                  No answer
                </th>
              </tr>
            </thead>
            <tbody>
              {summary.medicines.map((medicine) => (
                <tr key={medicine.medicine_id} className="border-b border-ink/20 tabular-nums">
                  <th scope="row" className="py-2 pr-2 font-bold sm:pr-3">
                    {medicine.name} {medicine.strength}
                    {!medicine.is_running && <span className="font-normal">, ended</span>}
                    <span className="block font-normal sm:hidden">{medicine.written_as}</span>
                  </th>
                  <td className="hidden py-2 pr-3 sm:table-cell">{medicine.written_as}</td>
                  <td className="py-2 pr-2 text-right sm:pr-3">
                    {medicine.due === 0 ? "–" : `${medicine.taken} of ${medicine.due}`}
                  </td>
                  <td className="py-2 pr-2 text-right sm:pr-3">{medicine.skipped}</td>
                  <td className="py-2 text-right">{medicine.no_answer}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Part>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Part title="How they felt" color="bg-hibiscus-light">
          {summary.symptoms.length === 0 && <p>Nothing noted.</p>}
          <ul className="space-y-2">
            {summary.symptoms.map((symptom) => (
              <li key={symptom.id}>
                <b>{formatDate(symptom.noted_on)}</b> {symptom.description}
              </li>
            ))}
          </ul>
        </Part>
        <Part title="Medicines to check together" color="bg-jamun-light">
          {summary.pairs.length === 0 && <p>Nothing in our short list for this mix.</p>}
          <ul className="space-y-3">
            {summary.pairs.map((pair) => (
              <li key={pair.first + pair.second}>
                <b>
                  {pair.first} + {pair.second}: {pairLooks[pair.level].label.toLowerCase()}
                </b>
                <br />
                {pair.why}
              </li>
            ))}
          </ul>
        </Part>
        <Part title="Appointments" color="bg-sky-light">
          {summary.visits.length === 0 && <p>No appointments planned.</p>}
          <ul className="space-y-2">
            {summary.visits.map((visit) => (
              <li key={visit.id}>
                <b>{visit.title}</b>, {formatDay(visit.starts_at)}, {formatTime(visit.starts_at)}
                {visit.is_done && " (done)"}
                {visit.is_unconfirmed && " (not confirmed)"}
              </li>
            ))}
          </ul>
        </Part>
        <Part title="Doctor’s notes" color="bg-teal-light">
          {summary.notes.length === 0 && <p>No notes yet.</p>}
          <ul className="space-y-3">
            {summary.notes.map((note) => (
              <li key={note.id}>
                <b>
                  {note.doctor_name}, {formatDate(note.created_at)}
                </b>
                <p className="whitespace-pre-line">{note.body}</p>
              </li>
            ))}
          </ul>
        </Part>
      </div>
      <p>
        Entered by the patient and family in the app. Not checked by a doctor or pharmacist. “No
        answer” means the reminder was not answered, so the dose may have been taken.
      </p>
    </div>
  );
}
