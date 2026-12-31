"use client";

/** Where home is: from the phone, or roughly from a PIN code. */

import { useState } from "react";
import { api, messageOf } from "@/lib/api";
import { Button, ErrorNote } from "./ui/basics";
import { Icon } from "./ui/icons";

const LOCATION_TIMEOUT_MS = 15_000;

export interface Place {
  latitude: number;
  longitude: number;
}

export function askForLocation(): Promise<Place> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) reject(new Error("This phone cannot share its location."));
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({ latitude: coords.latitude, longitude: coords.longitude }),
      () => reject(new Error("We could not get your location. Use your PIN code instead.")),
      { timeout: LOCATION_TIMEOUT_MS, maximumAge: 60_000 },
    );
  });
}

export function HomePlace({ onSaved }: { onSaved: () => Promise<unknown> }) {
  const [pinCode, setPinCode] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function save(find: () => Promise<Place>) {
    setIsBusy(true);
    setProblem("");
    try {
      const { latitude, longitude } = await find();
      await api.patch("/patients/me/profile", { latitude, longitude });
      await onSaved();
    } catch (error) {
      setProblem(error instanceof Error ? error.message : messageOf(error));
    }
    setIsBusy(false);
  }

  return (
    <div className="space-y-3">
      <Button disabled={isBusy} onClick={() => save(askForLocation)}>
        <Icon name="shop" />I am at home now, use this place
      </Button>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void save(() => api.get<Place>(`/pharmacies/areas/${pinCode}`));
        }}
      >
        <label htmlFor="pin-code" className="font-bold">
          Or type your PIN code
          <input
            id="pin-code"
            value={pinCode}
            onChange={(event) => setPinCode(event.target.value)}
            inputMode="numeric"
            pattern="[1-9][0-9]{5}"
            maxLength={6}
            required
            placeholder="400069"
            className="mt-1 block min-h-12 w-40 rounded-2xl border-2 border-ink/50 bg-white px-4 font-normal text-ink placeholder:text-ink-soft"
          />
        </label>
        <Button type="submit" color="white" disabled={isBusy}>
          Use PIN code
        </Button>
      </form>
      {problem && <ErrorNote message={problem} />}
    </div>
  );
}
