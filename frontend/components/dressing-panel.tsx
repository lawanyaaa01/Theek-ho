"use client";

/** Write down a dressing change, and see how the wound is doing over time. */

import { motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { formatDay } from "@/lib/format";
import type { Advice, Dressing, HomeChecks } from "@/lib/types";
import { AdviceCard } from "./advice-card";
import { PrivateImage } from "./private-image";
import { Button, ErrorNote, Field } from "./ui/basics";
import { Icon } from "./ui/icons";

const faces = ["😌", "🙂", "😐", "😟", "😣", "😭"];
const faceFor = (pain: number) => faces[Math.round(pain / 2)]!;

interface DressingPanelProps {
  patientId: string;
  checks: HomeChecks;
  onSaved: () => Promise<unknown>;
}

export function DressingPanel({ patientId, checks, onSaved }: DressingPanelProps) {
  const wounds = checks.tasks.filter((task) => task.kind === "dressing");
  const [woundId, setWoundId] = useState(wounds[0]?.id ?? "");
  const [pain, setPain] = useState(3);
  const [signs, setSigns] = useState<string[]>([]);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [isSaved, setIsSaved] = useState(false);
  const [problem, setProblem] = useState("");
  const history = checks.dressings.filter((change) => change.task_id === woundId);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData(form);
    body.set("task_id", woundId);
    body.set("pain", String(pain));
    body.set("signs", signs.join(","));
    if (!(body.get("photo") as File).size) body.delete("photo");
    setProblem("");
    try {
      const result = await api.sendForm<{ advice: Advice | null }>(
        `/patients/${patientId}/dressings`,
        body,
      );
      setAdvice(result.advice);
      setIsSaved(true);
      setSigns([]);
      form.reset();
      await onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <section className="space-y-4 rounded-[2rem] bg-white p-6 text-ink">
      <h2 className="flex items-center gap-3 text-3xl">
        <Icon name="bandage" className="size-10 text-jamun" />
        Wound and dressing
      </h2>
      {wounds.length === 0 && <p>No dressing is planned. Add one under “Plan a check”.</p>}
      {wounds.length > 1 && (
        <select
          aria-label="Which wound?"
          value={woundId}
          onChange={(event) => setWoundId(event.target.value)}
          className="min-h-12 w-full rounded-2xl border-2 border-ink/50 px-3"
        >
          {wounds.map((wound) => (
            <option key={wound.id} value={wound.id}>
              {wound.title}
            </option>
          ))}
        </select>
      )}
      {wounds.length > 0 && (
        <form onSubmit={save} className="space-y-4">
          <div>
            <label htmlFor="pain" className="flex items-center justify-between font-bold">
              Pain at the wound: {pain} of 10
              <motion.span
                key={faceFor(pain)}
                initial={{ scale: 0.4 }}
                animate={{ scale: 1 }}
                className="text-5xl"
                aria-hidden
              >
                {faceFor(pain)}
              </motion.span>
            </label>
            <input
              id="pain"
              type="range"
              min={0}
              max={10}
              value={pain}
              onChange={(event) => setPain(Number(event.target.value))}
              className="h-12 w-full accent-hibiscus"
            />
          </div>
          <fieldset>
            <legend className="mb-2 font-bold">Do you see any of these?</legend>
            <div className="grid grid-cols-1 gap-2 min-[430px]:grid-cols-2">
              {checks.wound_signs.map((sign) => (
                <label
                  key={sign.key}
                  className="flex min-h-12 items-center gap-3 rounded-2xl bg-ink/5 px-3 has-checked:bg-hibiscus has-checked:text-white"
                >
                  <input
                    type="checkbox"
                    checked={signs.includes(sign.key)}
                    onChange={(event) =>
                      setSigns(
                        event.target.checked
                          ? [...signs, sign.key]
                          : signs.filter((key) => key !== sign.key),
                      )
                    }
                    className="size-6 accent-ink"
                  />
                  {sign.label}
                </label>
              ))}
            </div>
          </fieldset>
          <Field
            id="photo"
            name="photo"
            type="file"
            accept="image/jpeg,image/png"
            label="Photo (optional). Only people on the list can see it"
          />
          <Field id="dressing-note" name="note" label="Note (optional)" maxLength={300} />
          {problem && <ErrorNote message={problem} />}
          <Button type="submit" className="w-full">
            I changed the dressing
          </Button>
          {isSaved && !advice && (
            <p role="status" className="rounded-3xl bg-leaf-light p-4 font-bold">
              Saved. No warning signs written down.
            </p>
          )}
          {advice && <AdviceCard advice={advice} />}
        </form>
      )}
      {history.length > 0 && <History patientId={patientId} history={history} />}
    </section>
  );
}

function History({ patientId, history }: { patientId: string; history: Dressing[] }) {
  return (
    <div>
      <h3 className="text-2xl">How it is going</h3>
      <ol className="mt-2 flex gap-3 overflow-x-auto pb-2">
        {history.map((change) => (
          <li
            key={change.id}
            className={`w-36 shrink-0 rounded-3xl p-3 text-center ${
              change.signs.length > 0 ? "bg-hibiscus-light" : "bg-leaf-light"
            }`}
          >
            {change.has_photo && (
              <PrivateImage
                path={`/patients/${patientId}/dressings/${change.id}/photo`}
                alt={`Wound on ${formatDay(change.changed_at)}`}
                className="mb-2 aspect-square w-full rounded-2xl object-cover"
              />
            )}
            <span className="block text-3xl" aria-hidden>
              {faceFor(change.pain)}
            </span>
            <b className="block">{formatDay(change.changed_at)}</b>
            Pain {change.pain}
            {change.signs.length > 0 && (
              <span className="block font-bold">{change.signs.join(", ")}</span>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
