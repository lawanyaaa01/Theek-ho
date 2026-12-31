"use client";

import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, useRef, useState } from "react";
import { askForLocation, type Place } from "@/components/home-place";
import { Button, ErrorNote, Field, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import { rupees, timeAgo } from "@/lib/format";
import type { Order, Pharmacy, StockImport, StockItem } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const importWords: Record<StockImport["status"], string> = {
  waiting: "Reading the file…",
  done: "Done",
  failed: "Could not use this file",
};

function Requests() {
  const { data: orders, mutate } = useApi<Order[]>("/pharmacy-desk/orders", {
    refreshInterval: 20_000,
  });
  const [problem, setProblem] = useState("");
  const waiting = orders?.filter((order) => order.status === "asked") ?? [];

  async function answer(order: Order, status: "ready" | "not_available") {
    setProblem("");
    try {
      await api.patch(`/pharmacy-desk/orders/${order.id}`, { status });
      await mutate();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <section className="rounded-[2rem] bg-marigold p-6">
      <h2 className="text-4xl">
        {waiting.length === 0 ? "No new requests" : `${waiting.length} waiting for you`}
      </h2>
      {problem && <ErrorNote message={problem} />}
      <ul className="mt-4 space-y-3">
        <AnimatePresence>
          {waiting.map((order) => (
            <motion.li
              key={order.id}
              layout
              exit={{ opacity: 0, x: 80 }}
              className="rounded-3xl bg-white p-5"
            >
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-2xl">{order.patient_name}</h3>
                <span>{timeAgo(order.created_at)}</span>
              </div>
              <ul className="my-2">
                {order.lines.map((line) => (
                  <li key={line.medicine_id}>
                    <b>{line.tablets}</b> × {line.name} {line.strength}
                  </li>
                ))}
              </ul>
              {order.delivery_address && (
                <p>
                  Bring to: <b>{order.delivery_address}</b>
                </p>
              )}
              <p>Check the prescription before you hand anything over.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button color="leaf" onClick={() => answer(order, "ready")}>
                  <Icon name="check" />
                  It is ready
                </Button>
                <Button color="quiet" onClick={() => answer(order, "not_available")}>
                  We do not have it
                </Button>
              </div>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
    </section>
  );
}

function StockPanel() {
  const [search, setSearch] = useState("");
  const { data: items, mutate } = useApi<StockItem[]>(
    `/pharmacy-desk/stock?search=${encodeURIComponent(search)}`,
    { keepPreviousData: true },
  );
  const { data: imports, mutate: reloadImports } = useApi<StockImport[]>(
    "/pharmacy-desk/stock/imports",
    {
      refreshInterval: (rows) => (rows?.[0]?.status === "waiting" ? 1500 : 0),
      onSuccess: () => void mutate(),
    },
  );
  const [problem, setProblem] = useState("");
  const [apiKey, setApiKey] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const latest = imports?.[0];

  async function run(action: () => Promise<unknown>) {
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  async function saveLine(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const line = {
      name: values.get("name"),
      strength: values.get("strength"),
      quantity: Number(values.get("quantity")),
      price_rupees: Number(values.get("price")),
    };
    await run(async () => {
      await api.put("/pharmacy-desk/stock", { lines: [line] });
      form.reset();
      await mutate();
    });
  }

  return (
    <section className="space-y-5 rounded-[2rem] bg-white p-6">
      <h2 className="text-4xl">Your shelf</h2>
      {problem && <ErrorNote message={problem} />}
      <div className="rounded-3xl bg-sky-light p-5">
        <h3 className="text-2xl">Send the whole list</h3>
        <p>
          Export a CSV from your billing software. The first row must say{" "}
          <b>name, strength, quantity, price</b>. Count tablets, and give the price of one tablet.
          Send it at least once a day: patients do not see stock older than 24 hours.
        </p>
        <input
          ref={fileInput}
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          aria-label="Stock file"
          tabIndex={-1}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file)
              void run(async () => {
                await api.upload("/pharmacy-desk/stock/file", "file", file);
                await reloadImports();
              });
            event.target.value = "";
          }}
        />
        <Button className="mt-3" onClick={() => fileInput.current?.click()}>
          <Icon name="file" />
          Choose the CSV file
        </Button>
        {latest && (
          <p role="status" className="mt-3 font-bold">
            {importWords[latest.status]}, {timeAgo(latest.created_at)}.{" "}
            {latest.status === "done" &&
              `${latest.rows_saved} saved${latest.rows_skipped ? `, ${latest.rows_skipped} rows skipped` : ""}.`}
            {latest.problem}
          </p>
        )}
      </div>

      <form onSubmit={saveLine} className="grid grid-cols-2 items-end gap-3 md:grid-cols-5">
        <Field id="stock-name" name="name" label="Medicine" maxLength={80} required />
        <Field id="stock-strength" name="strength" label="Strength" maxLength={30} />
        <Field id="stock-quantity" name="quantity" label="Tablets" type="number" min={0} required />
        <Field
          id="stock-price"
          name="price"
          label="₹ for one"
          type="number"
          min={0}
          step="0.01"
          required
        />
        <Button type="submit" className="col-span-2 min-h-13 md:col-span-1">
          Save line
        </Button>
      </form>

      <Field
        id="stock-search"
        label="Find on your shelf"
        value={search}
        maxLength={80}
        onChange={(event) => setSearch(event.target.value)}
      />
      <table className="w-full text-left">
        <thead>
          <tr className="border-b-2 border-ink">
            <th className="py-2">Medicine</th>
            <th className="py-2 text-right">Tablets</th>
            <th className="py-2 text-right">One costs</th>
          </tr>
        </thead>
        <tbody>
          {items?.map((item) => (
            <tr key={item.name + item.strength} className="border-b border-ink/15">
              <td className="py-2">
                <b>{item.name}</b> {item.strength}
              </td>
              <td
                className={`py-2 text-right ${item.quantity === 0 ? "font-bold text-hibiscus" : ""}`}
              >
                {item.quantity === 0 ? "None" : item.quantity}
              </td>
              <td className="py-2 text-right">{rupees(item.price_paise)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {items?.length === 0 && <p>Nothing found. Send your list or add a line.</p>}

      <details>
        <summary className="min-h-11 content-center font-bold">For your software company</summary>
        <p>
          Billing software can send changes by itself to{" "}
          <code>/api/v1/pharmacy-desk/stock/push</code> with this key. Making a new key switches the
          old one off.
        </p>
        <Button
          color="quiet"
          className="mt-2"
          onClick={() =>
            run(async () =>
              setApiKey((await api.post<{ api_key: string }>("/pharmacy-desk/api-key")).api_key),
            )
          }
        >
          Make a key
        </Button>
        {apiKey && (
          <p className="mt-2 break-all rounded-2xl bg-ink p-3 font-mono text-white">
            {apiKey}
            <span className="block font-body">Copy it now. We do not show it again.</span>
          </p>
        )}
      </details>
    </section>
  );
}

function ShopForm({
  pharmacy,
  onSaved,
}: {
  pharmacy: Pharmacy | null;
  onSaved: () => Promise<unknown>;
}) {
  const [place, setPlace] = useState<Place | null>(pharmacy);
  const [problem, setProblem] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    if (!place) {
      setProblem("Press “I am in the shop now” first, so patients can find you.");
      return;
    }
    setProblem("");
    try {
      await api.put("/pharmacy-desk/pharmacy", {
        ...values,
        latitude: place.latitude,
        longitude: place.longitude,
        delivers: values.delivers === "on",
      });
      await onSaved();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <form onSubmit={save} className="space-y-3 rounded-[2rem] bg-white p-6">
      <h2 className="text-3xl">{pharmacy ? "Your shop" : "Add your shop"}</h2>
      <Field
        id="shop-name"
        name="name"
        label="Name"
        maxLength={120}
        defaultValue={pharmacy?.name}
        required
      />
      <Field
        id="shop-address"
        name="address"
        label="Address"
        maxLength={200}
        defaultValue={pharmacy?.address}
        required
      />
      <div className="grid grid-cols-2 gap-3">
        <Field
          id="shop-pin"
          name="pin_code"
          label="PIN code"
          inputMode="numeric"
          pattern="[1-9][0-9]{5}"
          maxLength={6}
          defaultValue={pharmacy?.pin_code}
          required
        />
        <Field
          id="shop-phone"
          name="phone"
          type="tel"
          label="Phone"
          defaultValue={pharmacy?.phone}
          required
        />
        <Field
          id="shop-opens"
          name="opens_at"
          type="time"
          label="Opens"
          defaultValue={pharmacy?.opens_at.slice(0, 5) ?? "09:00"}
          required
        />
        <Field
          id="shop-closes"
          name="closes_at"
          type="time"
          label="Closes"
          defaultValue={pharmacy?.closes_at.slice(0, 5) ?? "22:00"}
          required
        />
      </div>
      <p>Open day and night? Write the same time twice.</p>
      <label className="flex min-h-12 items-center gap-3 font-bold">
        <input
          type="checkbox"
          name="delivers"
          defaultChecked={pharmacy?.delivers}
          className="size-6 accent-leaf"
        />
        We deliver
      </label>
      <Button
        color="marigold"
        onClick={() =>
          askForLocation()
            .then(setPlace)
            .catch((error: Error) => setProblem(error.message))
        }
      >
        <Icon name={place ? "check" : "shop"} />
        {place ? "Location is set. Set it again" : "I am in the shop now, use this place"}
      </Button>
      {problem && <ErrorNote message={problem} />}
      <Button type="submit" className="w-full">
        Save
      </Button>
    </form>
  );
}

export default function PharmacyDeskPage() {
  const { data: pharmacy, error, mutate } = useApi<Pharmacy | null>("/pharmacy-desk/pharmacy");
  return (
    <Room color="bg-leaf-light">
      <Wide>
        <PageTitle title={pharmacy?.name ?? "Pharmacy desk"} text={pharmacy?.address} />
        {error && <ErrorNote message={messageOf(error)} onRetry={() => mutate()} />}
        {pharmacy === undefined && !error && <Loading />}
        {pharmacy !== undefined && (
          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1.6fr_1fr]">
            {pharmacy && (
              <div className="space-y-6">
                <Requests />
                <StockPanel />
              </div>
            )}
            <ShopForm key={pharmacy?.id ?? "new"} pharmacy={pharmacy} onSaved={mutate} />
          </div>
        )}
      </Wide>
    </Room>
  );
}
