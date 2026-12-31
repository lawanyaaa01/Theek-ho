"use client";

import { motion } from "motion/react";
import { useState } from "react";
import useSWR from "swr";
import { HomePlace } from "@/components/home-place";
import { ShopRadar } from "@/components/shop-radar";
import { Button, ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Choices } from "@/components/ui/choices";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import { clockTime, howFar, rupees, timeAgo } from "@/lib/format";
import type { Order, PharmacyMatch, PharmacySearch, Profile } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const orderWords: Record<Order["status"], string> = {
  asked: "Waiting for an answer",
  ready: "Ready. Go and collect it",
  not_available: "They do not have it. Try another one",
  collected: "Collected",
  cancelled: "Cancelled",
};
type Days = "7" | "15" | "30";
const dayChoices: { value: Days; label: string }[] = [
  { value: "7", label: "7 days" },
  { value: "15", label: "15 days" },
  { value: "30", label: "30 days" },
];

function directionsTo(shop: PharmacyMatch): string {
  const place = `${shop.latitude},${shop.longitude}`;
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(place)}`;
}

interface ShopCardProps {
  shop: PharmacyMatch;
  number: number;
  isSelected: boolean;
  canDeliver: boolean;
  onAsk: (shop: PharmacyMatch, wantsDelivery: boolean) => Promise<void>;
}

function ShopCard({ shop, number, isSelected, canDeliver, onAsk }: ShopCardProps) {
  const [isAsking, setIsAsking] = useState(false);
  const newest = shop.items.map((item) => item.updated_at).filter((time) => time !== null);
  const found = shop.items.filter((item) => item.status === "in_stock").length;

  async function ask(wantsDelivery: boolean) {
    setIsAsking(true);
    await onAsk(shop, wantsDelivery);
    setIsAsking(false);
  }

  return (
    <motion.li
      layout
      id={`shop-${shop.id}`}
      className={`rounded-[2rem] bg-white p-5 text-ink outline-offset-4 ${isSelected ? "outline-4 outline-marigold" : ""}`}
    >
      <div className="flex items-start gap-4">
        <span
          className={`grid size-12 shrink-0 place-items-center rounded-full border-3 border-ink font-display text-2xl font-extrabold ${shop.has_everything ? "bg-marigold" : "bg-white"}`}
        >
          {number}
        </span>
        <div className="flex-1">
          <h2 className="text-3xl">{shop.name}</h2>
          <p>{shop.address}</p>
          <p className="font-bold">
            {howFar(shop.distance_metres)} away.{" "}
            {shop.is_open_now
              ? shop.opens_at === shop.closes_at
                ? "Open day and night"
                : `Open until ${clockTime(shop.closes_at)}`
              : `Closed now, opens ${clockTime(shop.opens_at)}`}
          </p>
        </div>
      </div>
      <p
        className={`mt-3 rounded-2xl p-3 text-xl font-bold ${shop.has_everything ? "bg-leaf-light" : "bg-marigold-light"}`}
      >
        {shop.has_everything
          ? `Has everything, about ${rupees(shop.total_paise ?? 0)}`
          : `Has ${found} of ${shop.items.length}`}
      </p>
      <ul className="mt-2 divide-y-2 divide-ink/10">
        {shop.items.map((item) => (
          <li key={item.medicine_id} className="flex items-center gap-3 py-2">
            <Icon
              name={item.status === "not_found" ? "cross" : "check"}
              className={`size-6 ${item.status === "in_stock" ? "text-leaf" : "text-hibiscus"}`}
            />
            <span className="flex-1">
              <b>{item.wanted}</b>
              {item.status === "few_left" && `, only ${item.quantity} left`}
              {item.found && !item.is_same_brand && (
                <span className="block">
                  As {item.found}: same ingredient, other brand. Let the pharmacist confirm.
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
      {newest.length > 0 && <p>Stock updated {timeAgo(newest.sort()[0]!)}.</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button color="leaf" disabled={isAsking || found === 0} onClick={() => ask(false)}>
          Keep it for me
        </Button>
        {shop.delivers && canDeliver && (
          <Button color="marigold" disabled={isAsking || found === 0} onClick={() => ask(true)}>
            Bring it home
          </Button>
        )}
        <a
          href={directionsTo(shop)}
          target="_blank"
          rel="noreferrer"
          className="inline-flex min-h-12 items-center rounded-2xl bg-ink/10 px-5 text-lg font-bold hover:bg-ink/20"
        >
          Directions
        </a>
        <a
          href={`tel:${shop.phone}`}
          className="inline-flex min-h-12 items-center gap-2 rounded-2xl bg-ink/10 px-5 text-lg font-bold hover:bg-ink/20"
        >
          <Icon name="phone" className="size-5" />
          Call
        </a>
      </div>
    </motion.li>
  );
}

function MyRequests({ orders, onChange }: { orders: Order[]; onChange: () => Promise<unknown> }) {
  const open = orders.filter((order) => ["asked", "ready"].includes(order.status));
  const shown = open.length > 0 ? open : orders.slice(0, 1);
  if (shown.length === 0) return null;
  const close = async (order: Order, action: "collected" | "cancel") => {
    await api.post(`/pharmacies/orders/${order.id}/${action}`);
    await onChange();
  };
  return (
    <section className="mb-6 rounded-[2rem] bg-marigold p-6 text-ink">
      <h2 className="text-3xl">Your requests</h2>
      <ul>
        {shown.map((order) => (
          <li key={order.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
            <span>
              <b className="block text-xl">{order.pharmacy_name}</b>
              {orderWords[order.status]}. {order.pharmacy_phone}
            </span>
            <span className="flex gap-2">
              {order.status === "ready" && (
                <Button color="leaf" onClick={() => close(order, "collected")}>
                  I have it
                </Button>
              )}
              {(order.status === "asked" || order.status === "ready") && (
                <Button color="white" onClick={() => close(order, "cancel")}>
                  Cancel
                </Button>
              )}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function PharmacyPage() {
  const { data: profile, mutate: reloadProfile } = useApi<Profile>("/patients/me/profile");
  const { data: orders = [], mutate: reloadOrders } = useApi<Order[]>("/pharmacies/orders", {
    refreshInterval: 30_000,
  });
  const [days, setDays] = useState<Days>("30");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isMoving, setIsMoving] = useState(false);
  const [problem, setProblem] = useState("");
  const home =
    profile?.latitude != null && profile.longitude != null
      ? { latitude: profile.latitude, longitude: profile.longitude }
      : null;
  const { data: search, error } = useSWR<PharmacySearch>(
    home ? ["pharmacies", days, home.latitude, home.longitude] : null,
    () => api.post("/pharmacies/search", { days: Number(days) }),
    { shouldRetryOnError: false },
  );

  async function ask(shop: PharmacyMatch, wantsDelivery: boolean) {
    setProblem("");
    try {
      await api.post(`/pharmacies/${shop.id}/orders`, {
        medicine_ids: shop.items
          .filter((item) => item.status === "in_stock")
          .map((item) => item.medicine_id),
        days: Number(days),
        wants_delivery: wantsDelivery,
      });
      await reloadOrders();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  function select(id: string) {
    setSelectedId(id);
    document.getElementById(`shop-${id}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <Room color="bg-leaf-light">
      <Wide>
        <PageTitle
          title="Find a pharmacy"
          text="The nearest one that has all your medicines, so you make one trip."
        />
        <MyRequests orders={orders} onChange={reloadOrders} />
        {problem && <ErrorNote message={problem} />}
        {!profile && <Loading />}
        {profile && (!home || isMoving) && (
          <section className="mb-6 rounded-[2rem] bg-sky p-6">
            <h2 className="mb-3 text-3xl">Where is home?</h2>
            <HomePlace
              onSaved={async () => {
                await reloadProfile();
                setIsMoving(false);
              }}
            />
            <p className="mt-3">We use it only to measure distance. Pharmacies do not see it.</p>
          </section>
        )}
        {error && <ErrorNote message={messageOf(error)} />}
        {home && !search && !error && <Loading text="Looking at the shelves near you" />}
        {home && search && (
          <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1fr_1.5fr]">
            <div className="space-y-4 lg:sticky lg:top-24">
              <ShopRadar
                home={home}
                shops={search.pharmacies}
                selectedId={selectedId}
                onSelect={select}
              />
              <p>
                <b>Yellow pins</b> have everything. We looked up to {search.searched_km} km away.
              </p>
              <Choices label="Enough for" options={dayChoices} value={days} onChange={setDays} />
              <Button color="plain" className="px-0" onClick={() => setIsMoving(!isMoving)}>
                Home is somewhere else
              </Button>
            </div>
            <ul className="space-y-5">
              {search.pharmacies.map((shop, index) => (
                <ShopCard
                  key={shop.id}
                  shop={shop}
                  number={index + 1}
                  isSelected={shop.id === selectedId}
                  canDeliver={Boolean(profile?.address)}
                  onAsk={ask}
                />
              ))}
              {search.pharmacies.length === 0 && (
                <li className="rounded-[2rem] bg-white p-6 text-xl">
                  No pharmacy on this app has these within {search.searched_km} km yet. Call your
                  usual pharmacy, and show them your{" "}
                  <a href="/chart" className="font-bold underline">
                    medicine chart
                  </a>
                  .
                </li>
              )}
            </ul>
          </div>
        )}
      </Wide>
    </Room>
  );
}
