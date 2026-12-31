"use client";

/** Allergies, conditions, meal times and home. Hospital staff can fill it with the patient. */

import { type FormEvent, useState } from "react";
import { api, messageOf } from "@/lib/api";
import type { Diet, Profile } from "@/lib/types";
import { Button, ErrorNote, Field } from "./ui/basics";
import { Choices, TagList } from "./ui/choices";

const COMMON_ALLERGIES = [
  "Penicillin",
  "Ibuprofen",
  "Milk",
  "Peanut",
  "Nuts",
  "Gluten",
  "Egg",
  "Fish",
];
const COMMON_CONDITIONS = [
  "Type 2 diabetes",
  "High blood pressure",
  "Heart disease",
  "Kidney disease",
  "Asthma",
];
const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((group) => ({
  value: group,
  label: group,
}));
const diets: { value: Diet; label: string }[] = [
  { value: "anything", label: "Everything" },
  { value: "vegetarian", label: "Vegetarian" },
  { value: "eggetarian", label: "Vegetarian and egg" },
  { value: "jain", label: "Jain" },
  { value: "vegan", label: "Vegan" },
];

interface ProfileFormProps {
  patientId: string;
  profile: Profile;
  onSaved: () => Promise<unknown>;
}

export function ProfileForm({ patientId, profile, onSaved }: ProfileFormProps) {
  const [allergies, setAllergies] = useState(profile.allergies);
  const [conditions, setConditions] = useState(profile.conditions);
  const [diet, setDiet] = useState(profile.diet);
  const [bloodGroup, setBloodGroup] = useState(profile.blood_group);
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setProblem("");
    setMessage("");
    try {
      await api.patch(`/patients/${patientId}/profile`, {
        ...values,
        birth_date: values.birth_date || null,
        blood_group: bloodGroup,
        allergies,
        conditions,
        diet,
      });
      await onSaved();
      setMessage("Saved.");
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <form onSubmit={save} className="grid grid-cols-1 items-start gap-6 text-ink lg:grid-cols-2">
      <section className="space-y-5 rounded-[2rem] bg-white p-6">
        <h2 className="text-3xl">For your safety</h2>
        <TagList
          id="allergies"
          label="Allergies"
          hint="Every new medicine and recipe is checked against these. Write in English letters."
          suggestions={COMMON_ALLERGIES}
          values={allergies}
          onChange={setAllergies}
        />
        <TagList
          id="conditions"
          label="Conditions"
          hint="Doctors at other hospitals see these."
          suggestions={COMMON_CONDITIONS}
          values={conditions}
          onChange={setConditions}
        />
        <Choices
          label="Blood group"
          options={BLOOD_GROUPS}
          value={bloodGroup}
          onChange={setBloodGroup}
        />
        <Field
          id="birth_date"
          name="birth_date"
          type="date"
          label="Birth date"
          defaultValue={profile.birth_date ?? ""}
        />
      </section>
      <div className="space-y-6">
        <section className="space-y-4 rounded-[2rem] bg-marigold p-6">
          <h2 className="text-3xl">Your day</h2>
          <p>
            Tablets follow your meals. “Before food” means 30 minutes before the time you write.
          </p>
          <div className="grid grid-cols-[repeat(auto-fit,minmax(8.5rem,1fr))] gap-3">
            <Field
              id="breakfast_at"
              name="breakfast_at"
              type="time"
              label="Breakfast"
              defaultValue={profile.breakfast_at.slice(0, 5)}
              required
            />
            <Field
              id="lunch_at"
              name="lunch_at"
              type="time"
              label="Lunch"
              defaultValue={profile.lunch_at.slice(0, 5)}
              required
            />
            <Field
              id="dinner_at"
              name="dinner_at"
              type="time"
              label="Dinner"
              defaultValue={profile.dinner_at.slice(0, 5)}
              required
            />
          </div>
          <Choices label="What do you eat?" options={diets} value={diet} onChange={setDiet} />
        </section>
        <section className="space-y-3 rounded-[2rem] bg-white p-6">
          <h2 className="text-3xl">People and home</h2>
          <Field
            id="emergency_name"
            name="emergency_name"
            label="Who to call in an emergency"
            maxLength={80}
            defaultValue={profile.emergency_name}
          />
          <Field
            id="emergency_phone"
            name="emergency_phone"
            type="tel"
            label="Their phone"
            defaultValue={profile.emergency_phone}
          />
          <Field
            id="phone"
            name="phone"
            type="tel"
            label="Your phone"
            defaultValue={profile.phone}
          />
          <Field
            id="address"
            name="address"
            label="Address, used only for deliveries you ask for"
            maxLength={200}
            defaultValue={profile.address}
          />
        </section>
        {problem && <ErrorNote message={problem} />}
        <Button type="submit" color="leaf" className="min-h-14 w-full text-xl">
          Save
        </Button>
        {message && (
          <p role="status" className="rounded-2xl bg-leaf-light p-3 text-center font-bold">
            {message}
          </p>
        )}
      </div>
    </form>
  );
}
