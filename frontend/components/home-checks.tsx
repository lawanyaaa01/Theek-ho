"use client";

/** Blood pressure, sugar and dressings. The patient, family and hospital staff share it. */

import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { formatDay, formatTime, relativeDay } from "@/lib/format";
import type { CareTask, CheckKind, HomeChecks, Reading, SugarMoment } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { AdviceCard } from "./advice-card";
import { DressingPanel } from "./dressing-panel";
import { type Line, ReadingsChart } from "./readings-chart";
import { Button, ErrorNote, Field, Loading } from "./ui/basics";
import { Choices } from "./ui/choices";
import { Icon, type IconName } from "./ui/icons";

const kindIcons: Record<CheckKind, IconName> = {
  blood_pressure: "heart",
  blood_sugar: "drop",
  dressing: "bandage",
};

const pressureLines: Line[] = [
  { name: "Upper", color: "#d61f5c", pick: (reading) => reading.systolic! },
  { name: "Lower", color: "#5a2a9c", pick: (reading) => reading.diastolic! },
];
const sugarLines: Line[] = [
  { name: "Sugar", color: "#ff7a2f", pick: (reading) => reading.sugar_mg_dl! },
];

const sugarMoments: { value: SugarMoment; label: string }[] = [
  { value: "before_food", label: "Before food" },
  { value: "after_food", label: "2 hours after food" },
  { value: "any_time", label: "Other time" },
];

function DueToday({ tasks }: { tasks: CareTask[] }) {
  const due = tasks.filter((task) => task.is_due);
  return (
    <section className="rounded-[2rem] bg-ink p-6 text-white">
      <h2 className="text-4xl">
        {due.length === 0 ? "Nothing due today" : `${due.length} to do today`}
      </h2>
      <ul className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        {tasks.map((task, index) => (
          <motion.li
            key={task.id}
            initial={{ y: 30, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: index * 0.1 }}
            className={`rounded-3xl p-4 text-ink ${task.is_due ? "bg-marigold" : "bg-white"}`}
          >
            <span className="flex items-center gap-2">
              <Icon
                name={kindIcons[task.kind]}
                className={`size-9 ${task.is_due ? "animate-bell" : ""}`}
              />
              <b className="text-xl leading-tight">{task.title}</b>
            </span>
            <p className="mt-1">
              {task.is_due
                ? task.days_late > 0
                  ? `${task.days_late} ${task.days_late === 1 ? "day" : "days"} late`
                  : "Due today"
                : task.next_due_on
                  ? `Next ${relativeDay(task.next_due_on)}`
                  : "Finished"}
            </p>
            {task.instructions && <p>{task.instructions}</p>}
          </motion.li>
        ))}
        {tasks.length === 0 && <li>No checks are planned yet.</li>}
      </ul>
    </section>
  );
}

interface ReadingFormProps {
  patientId: string;
  kind: "blood_pressure" | "blood_sugar";
  onSaved: () => Promise<unknown>;
}

function ReadingForm({ patientId, kind, onSaved }: ReadingFormProps) {
  const [moment, setMoment] = useState<SugarMoment>("before_food");
  const [saved, setSaved] = useState<Reading>();
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const isPressure = kind === "blood_pressure";

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const number = (name: string) => (values.get(name) ? Number(values.get(name)) : null);
    setIsSaving(true);
    setProblem("");
    try {
      const body = isPressure
        ? {
            systolic: number("systolic"),
            diastolic: number("diastolic"),
            pulse: number("pulse"),
          }
        : { sugar_mg_dl: number("sugar"), sugar_moment: moment };
      setSaved(
        await api.post<Reading>(`/patients/${patientId}/readings`, {
          kind,
          ...body,
        }),
      );
      form.reset();
      await onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsSaving(false);
  }

  return (
    <form onSubmit={save} className="space-y-3">
      {isPressure ? (
        <div className="grid grid-cols-3 gap-2">
          <Field
            id="systolic"
            name="systolic"
            label="Upper"
            type="number"
            inputMode="numeric"
            min={50}
            max={300}
            placeholder="120"
            required
          />
          <Field
            id="diastolic"
            name="diastolic"
            label="Lower"
            type="number"
            inputMode="numeric"
            min={30}
            max={200}
            placeholder="80"
            required
          />
          <Field
            id="pulse"
            name="pulse"
            label="Pulse"
            type="number"
            inputMode="numeric"
            min={20}
            max={250}
            placeholder="72"
          />
        </div>
      ) : (
        <>
          <Field
            id="sugar"
            name="sugar"
            label="Sugar, mg/dL"
            type="number"
            inputMode="numeric"
            min={10}
            max={900}
            placeholder="110"
            required
          />
          <Choices label="When?" options={sugarMoments} value={moment} onChange={setMoment} />
        </>
      )}
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" className="w-full" disabled={isSaving}>
        {isSaving ? "Saving…" : "Save"}
      </Button>
      <AnimatePresence>
        {saved && <AdviceCard key={saved.id} advice={saved.advice} />}
      </AnimatePresence>
    </form>
  );
}

function ReadingPanel(props: ReadingFormProps & { readings: Reading[] }) {
  const isPressure = props.kind === "blood_pressure";
  const newest = props.readings[0];
  return (
    <section className="space-y-4 rounded-[2rem] bg-white p-6 text-ink">
      <h2 className="flex items-center gap-3 text-3xl">
        <Icon
          name={kindIcons[props.kind]}
          className={`size-10 ${isPressure ? "animate-beat text-hibiscus" : "animate-bob text-tangerine"}`}
        />
        {isPressure ? "Blood pressure" : "Blood sugar"}
      </h2>
      {newest && (
        <p className="text-xl">
          <b className="font-display text-5xl font-extrabold">
            {isPressure ? `${newest.systolic}/${newest.diastolic}` : newest.sugar_mg_dl}
          </b>{" "}
          {newest.advice.title}, {formatDay(newest.measured_at)}, {formatTime(newest.measured_at)}
        </p>
      )}
      {props.readings.length > 1 && (
        <ReadingsChart
          readings={props.readings}
          lines={isPressure ? pressureLines : sugarLines}
          band={
            isPressure
              ? { from: 60, to: 120, label: "Normal upper number is under 120" }
              : { from: 80, to: 130, label: "Usual target before food" }
          }
        />
      )}
      <ReadingForm {...props} />
    </section>
  );
}

function TaskForm({ patientId, onSaved }: { patientId: string; onSaved: () => Promise<unknown> }) {
  const [kind, setKind] = useState<CheckKind>("dressing");
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setProblem("");
    try {
      await api.post(`/patients/${patientId}/care-tasks`, {
        kind,
        title: values.get("title"),
        instructions: values.get("instructions"),
        every_days: Number(values.get("every_days")),
        ends_on: values.get("ends_on") || null,
      });
      form.reset();
      await onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <form onSubmit={save} className="space-y-3 rounded-[2rem] bg-marigold-light p-6 text-ink">
      <h2 className="text-3xl">Plan a check</h2>
      <Choices
        label="What?"
        options={[
          { value: "dressing", label: "Wound dressing" },
          { value: "blood_pressure", label: "Blood pressure" },
          { value: "blood_sugar", label: "Blood sugar" },
        ]}
        value={kind}
        onChange={setKind}
      />
      <Field
        id="task-title"
        name="title"
        label="Name"
        maxLength={80}
        required
        placeholder={kind === "dressing" ? "Left knee wound" : "Morning check"}
      />
      <Field id="task-how" name="instructions" label="How to do it" maxLength={300} />
      <div className="grid grid-cols-2 gap-3">
        <Field
          id="task-every"
          name="every_days"
          label="Every how many days"
          type="number"
          min={1}
          max={60}
          defaultValue={1}
          required
        />
        <Field id="task-end" name="ends_on" label="Until (optional)" type="date" />
      </div>
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" className="w-full">
        Add to the plan
      </Button>
    </form>
  );
}

function PlanList({
  tasks,
  patientId,
  onChange,
}: {
  tasks: CareTask[];
  patientId: string;
  onChange: () => Promise<unknown>;
}) {
  if (tasks.length === 0) return null;
  return (
    <ul className="divide-y-2 divide-ink/10 rounded-[2rem] bg-white px-6 py-3 text-ink">
      {tasks.map((task) => (
        <li key={task.id} className="flex items-center justify-between gap-3 py-2">
          <span>
            <b>{task.title}</b>, every {task.every_days === 1 ? "day" : `${task.every_days} days`}
            {task.ends_on && `, until ${formatDay(task.ends_on)}`}
          </span>
          <Button
            color="plain"
            onClick={async () => {
              await api.delete(`/patients/${patientId}/care-tasks/${task.id}`);
              await onChange();
            }}
          >
            Stop
          </Button>
        </li>
      ))}
    </ul>
  );
}

export function HomeChecksView({ patientId, canPlan }: { patientId: string; canPlan: boolean }) {
  const { data: checks, error, mutate } = useApi<HomeChecks>(`/patients/${patientId}/home-checks`);
  if (error) return <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />;
  if (!checks) return <Loading />;

  const ofKind = (kind: CheckKind) => checks.readings.filter((reading) => reading.kind === kind);
  return (
    <div className="space-y-6">
      <DueToday tasks={checks.tasks} />
      {checks.insights.map((insight) => (
        <section key={insight.noticed} className="rounded-[2rem] bg-jamun p-6 text-white">
          <h2 className="text-3xl">{insight.noticed}</h2>
          <p className="mt-1 text-xl">{insight.why_it_matters}</p>
          <p className="mt-1 text-xl font-bold text-marigold">{insight.suggestion}</p>
        </section>
      ))}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        <ReadingPanel
          patientId={patientId}
          kind="blood_pressure"
          readings={ofKind("blood_pressure")}
          onSaved={mutate}
        />
        <ReadingPanel
          patientId={patientId}
          kind="blood_sugar"
          readings={ofKind("blood_sugar")}
          onSaved={mutate}
        />
        <DressingPanel patientId={patientId} checks={checks} onSaved={mutate} />
        {canPlan && (
          <div className="space-y-4">
            <TaskForm patientId={patientId} onSaved={mutate} />
            <PlanList tasks={checks.tasks} patientId={patientId} onChange={mutate} />
          </div>
        )}
      </div>
    </div>
  );
}
