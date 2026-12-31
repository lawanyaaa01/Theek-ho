"use client";

import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { SummaryView } from "@/components/summary-view";
import { Button, ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import type { Summary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function SummaryPage() {
  const { data: summary, error, mutate } = useApi<Summary>("/patients/me/summary");
  const [problem, setProblem] = useState("");

  async function run(action: Promise<unknown>) {
    setProblem("");
    try {
      await action;
      await mutate();
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  async function addQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    await run(api.post("/questions", { body: new FormData(form).get("body") }));
    form.reset();
  }

  return (
    <Room color="bg-teal text-white">
      <Wide>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <PageTitle
            title="Doctor summary"
            text={
              summary ? `${summary.patient_name}${summary.reason && `, ${summary.reason}`}` : ""
            }
          />
          <Button color="marigold" className="no-print mb-6" onClick={() => window.print()}>
            <Icon name="print" />
            Print or save as PDF
          </Button>
        </div>
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!summary && !error && <Loading />}
        {summary && (
          <SummaryView
            summary={summary}
            questions={
              <>
                <ul className="space-y-2">
                  <AnimatePresence>
                    {summary.questions.map((question) => (
                      <motion.li
                        key={question.id}
                        layout
                        exit={{ opacity: 0, x: 60 }}
                        className="flex items-center gap-2 text-xl"
                      >
                        <span className="flex-1">{question.body}</span>
                        <button
                          type="button"
                          aria-label={`Remove question: ${question.body}`}
                          onClick={() => run(api.delete(`/questions/${question.id}`))}
                          className="no-print grid size-12 place-items-center rounded-full hover:bg-white/50"
                        >
                          <Icon name="cross" />
                        </button>
                      </motion.li>
                    ))}
                  </AnimatePresence>
                </ul>
                <form onSubmit={addQuestion} className="no-print mt-3 flex gap-2">
                  <label htmlFor="body" className="sr-only">
                    Add a question
                  </label>
                  <input
                    id="body"
                    name="body"
                    required
                    maxLength={300}
                    placeholder="Add a question"
                    className="min-h-12 min-w-0 flex-1 rounded-2xl border-2 border-ink/50 bg-white px-4 placeholder:text-ink-soft"
                  />
                  <Button type="submit">Add</Button>
                </form>
                {problem && <ErrorNote message={problem} />}
              </>
            }
          />
        )}
      </Wide>
    </Room>
  );
}
