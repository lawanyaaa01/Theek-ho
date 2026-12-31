"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { type FormEvent, useState } from "react";
import { colorFor } from "@/components/dose-card";
import { type SlotCounts, SlotStepper } from "@/components/slot-stepper";
import {
  Button,
  ButtonLink,
  ErrorNote,
  Field,
  Loading,
  PageTitle,
  Room,
  Wide,
} from "@/components/ui/basics";
import { Choices } from "@/components/ui/choices";
import { Icon, SlotIcon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import { clockTime, formatDate, formatDay, indianDay, mealWords, timingNames } from "@/lib/format";
import type { FoodTiming, Medicine, Slot } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const SLOTS: Slot[] = ["morning", "noon", "night"];
const POCKETS = 15;
const LOW_STOCK_DAYS = 3;
const TIMINGS = (Object.keys(timingNames) as FoodTiming[]).map((value) => ({
  value,
  label: timingNames[value],
}));
const NO_TABLETS: SlotCounts = { morning: 0, noon: 0, night: 0 };

function BlisterStrip({ stock, color }: { stock: number; color: string }) {
  const filled = Math.min(stock, POCKETS);
  return (
    <div
      role="img"
      aria-label={`${stock} tablets left`}
      className="grid grid-cols-5 gap-2 rounded-2xl bg-[#c9d2da] p-3"
    >
      {Array.from({ length: POCKETS }, (_, index) => {
        const isFull = index < filled;
        return (
          <span
            key={index}
            className="grid aspect-square place-items-center rounded-full bg-[#a5b1bc]"
          >
            {isFull && (
              <motion.span
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                transition={{ delay: index * 0.035, type: "spring", stiffness: 300, damping: 14 }}
                className="size-[82%] rounded-full border-[3px] border-white/70"
                style={{ background: color }}
              />
            )}
          </span>
        );
      })}
    </div>
  );
}

function MedicineCard({ medicine, onChange }: { medicine: Medicine; onChange: () => void }) {
  const [newStock, setNewStock] = useState("");
  const [problem, setProblem] = useState("");
  const isFinished = medicine.ends_on !== null && medicine.ends_on < indianDay(new Date());
  const isLow = !isFinished && medicine.days_left !== null && medicine.days_left <= LOW_STOCK_DAYS;

  async function run(action: Promise<unknown>) {
    setProblem("");
    try {
      await action;
      onChange();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  async function saveStock(event: FormEvent) {
    event.preventDefault();
    await run(api.patch(`/medicines/${medicine.id}/stock`, { stock: Number(newStock) }));
    setNewStock("");
  }

  return (
    <motion.li
      layout
      exit={{ opacity: 0, scale: 0.85 }}
      className={`flex flex-col gap-4 rounded-[2rem] p-5 text-ink ${isFinished ? "bg-jamun-light" : "bg-white"}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-3xl">
            {medicine.name} <span className="whitespace-nowrap">{medicine.strength}</span>
          </h2>
          {medicine.used_for && <p>Often used for: {medicine.used_for.toLowerCase()}</p>}
        </div>
        {isLow && (
          <Link
            href="/pharmacy"
            className="animate-sway shrink-0 rounded-xl bg-tangerine px-3 py-1 font-bold underline"
          >
            Buy soon
          </Link>
        )}
      </div>
      <ul className="space-y-1">
        {SLOTS.filter((slot) => medicine[slot] > 0).map((slot, index) => (
          <li key={slot} className="flex items-center gap-2">
            <SlotIcon slot={slot} />
            <span>
              <b>{medicine.times[index] && clockTime(medicine.times[index])}</b>,{" "}
              {mealWords(slot, medicine.food_timing).toLowerCase()}, {medicine[slot]}{" "}
              {medicine[slot] === 1 ? "tablet" : "tablets"}
            </span>
          </li>
        ))}
        {medicine.times.length === 0 && <li className="font-bold">Only when needed</li>}
      </ul>
      {!isFinished && (
        <p className="font-bold">
          {medicine.ends_on
            ? `Until ${formatDay(medicine.ends_on)}`
            : "No end date. Do not stop on your own"}
        </p>
      )}
      {isFinished ? (
        <p className="font-bold">Course finished on {formatDate(medicine.ends_on!)}. Well done.</p>
      ) : (
        medicine.stock !== null && (
          <div className="flex flex-wrap items-center gap-4">
            <div className="w-40 shrink-0">
              <BlisterStrip stock={medicine.stock} color={colorFor(medicine.name)} />
            </div>
            <p className="font-display text-xl font-extrabold leading-tight">
              {medicine.stock} left
              {medicine.days_left !== null && (
                <span className="block font-body text-lg font-normal">
                  about {medicine.days_left} {medicine.days_left === 1 ? "day" : "days"}
                </span>
              )}
            </p>
          </div>
        )
      )}
      {problem && <ErrorNote message={problem} />}
      <details className="mt-auto">
        <summary className="min-h-11 content-center font-bold underline underline-offset-4">
          Update or remove
        </summary>
        <form onSubmit={saveStock} className="mt-3 flex items-end gap-2">
          <Field
            id={`stock-${medicine.id}`}
            label="Tablets you have now"
            type="number"
            min={0}
            max={2000}
            required
            value={newStock}
            onChange={(event) => setNewStock(event.target.value)}
          />
          <Button type="submit">Save</Button>
        </form>
        <Button
          color="plain"
          className="mt-2 px-0 text-hibiscus"
          onClick={() => run(api.delete(`/medicines/${medicine.id}`))}
        >
          Remove from my list
        </Button>
        <p>Only remove a medicine if your doctor has told you to stop it.</p>
      </details>
    </motion.li>
  );
}

function AddMedicine({ onAdded }: { onAdded: () => void }) {
  const [slots, setSlots] = useState<SlotCounts>(NO_TABLETS);
  const [timing, setTiming] = useState<FoodTiming>("any_time");
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const stock = values.get("stock");
    setIsSaving(true);
    setProblem("");
    try {
      await api.post("/medicines", {
        name: values.get("name"),
        strength: values.get("strength"),
        ...slots,
        food_timing: timing,
        ends_on: values.get("ends_on") || null,
        stock: stock ? Number(stock) : null,
      });
      form.reset();
      setSlots(NO_TABLETS);
      onAdded();
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsSaving(false);
  }

  return (
    <form onSubmit={submit} className="space-y-4 rounded-[2rem] bg-marigold-light p-6 text-ink">
      <h2 className="text-3xl">Add a medicine</h2>
      <p>Copy it from your paper or strip.</p>
      <Field id="name" name="name" label="Name" maxLength={80} required placeholder="Metformin" />
      <div className="grid grid-cols-2 gap-3">
        <Field id="strength" name="strength" label="Strength" maxLength={30} placeholder="500 mg" />
        <Field id="stock" name="stock" label="How many left" type="number" min={0} max={2000} />
      </div>
      <SlotStepper value={slots} onChange={setSlots} />
      <Choices label="When to take it" options={TIMINGS} value={timing} onChange={setTiming} />
      <Field id="ends_on" name="ends_on" type="date" label="Last day (leave empty if none)" />
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" disabled={isSaving} className="w-full">
        {isSaving ? "Saving…" : "Add medicine"}
      </Button>
    </form>
  );
}

export default function MedicinesPage() {
  const { data: medicines, error, mutate } = useApi<Medicine[]>("/medicines");
  return (
    <Room color="bg-jamun text-white">
      <Wide>
        <PageTitle title="Medicines" text="What you take, when, and how many tablets are left." />
        <div className="mb-6 flex flex-wrap gap-3">
          <ButtonLink href="/pharmacy" color="marigold">
            <Icon name="shop" />
            Find a pharmacy that has them
          </ButtonLink>
          <ButtonLink href="/chart" color="white">
            <Icon name="print" />
            Print a chart for the fridge
          </ButtonLink>
        </div>
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {!medicines && !error && <Loading />}
        {medicines && (
          <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[2fr_1fr]">
            <ul className="grid grid-cols-1 items-stretch gap-5 sm:grid-cols-2">
              <AnimatePresence>
                {medicines.map((medicine) => (
                  <MedicineCard key={medicine.id} medicine={medicine} onChange={() => mutate()} />
                ))}
              </AnimatePresence>
              {medicines.length === 0 && (
                <li className="rounded-[2rem] bg-white p-6 text-ink sm:col-span-2">
                  <h2 className="text-3xl">Nothing here yet</h2>
                  <p className="my-3">Add your discharge paper, or type a medicine in.</p>
                  <ButtonLink href="/paper">Add my paper</ButtonLink>
                </li>
              )}
            </ul>
            <AddMedicine onAdded={() => mutate()} />
          </div>
        )}
      </Wide>
    </Room>
  );
}
