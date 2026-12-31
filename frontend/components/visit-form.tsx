"use client";

import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { toIndianTime } from "@/lib/format";
import { Button, ErrorNote, Field } from "./ui/basics";

interface VisitFormProps {
  /** The patient's own list, or a doctor planning a visit for one patient. */
  path: string;
  onSaved: () => void;
}

export function VisitForm({ path, onSaved }: VisitFormProps) {
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setIsSaving(true);
    setProblem("");
    try {
      await api.post(path, {
        title: values.get("title"),
        place: values.get("place"),
        starts_at: toIndianTime(String(values.get("day")), String(values.get("time"))),
      });
      form.reset();
      onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsSaving(false);
  }

  return (
    <form onSubmit={save} className="space-y-4 rounded-[2rem] bg-white p-6 text-ink">
      <h2 className="text-3xl">Add an appointment</h2>
      <Field
        id="title"
        name="title"
        label="What is it for?"
        maxLength={80}
        required
        placeholder="Blood test"
      />
      <Field id="place" name="place" label="Where?" maxLength={120} placeholder="City lab" />
      <div className="grid grid-cols-1 gap-3 min-[430px]:grid-cols-2">
        <Field id="day" name="day" type="date" label="Day" required />
        <Field id="time" name="time" type="time" label="Time" required />
      </div>
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" disabled={isSaving} className="w-full">
        {isSaving ? "Saving…" : "Save appointment"}
      </Button>
    </form>
  );
}
