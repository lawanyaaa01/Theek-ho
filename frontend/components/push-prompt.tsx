"use client";

/** Offers phone notifications. Shows nothing where they cannot work or are already on. */

import { useEffect, useState } from "react";
import { api, messageOf } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { Button } from "./ui/basics";
import { Icon } from "./ui/icons";

function toBytes(base64Url: string): Uint8Array<ArrayBuffer> {
  const base64 = base64Url.replaceAll("-", "+").replaceAll("_", "/");
  return Uint8Array.from(atob(base64), (letter) => letter.charCodeAt(0));
}

export function PushPrompt() {
  const { data: publicKey } = useApi<string | null>("/notifications/push-key");
  const [canAsk, setCanAsk] = useState(false);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const isSupported = "serviceWorker" in navigator && "PushManager" in window;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- only the browser knows this
    setCanAsk(isSupported && Notification.permission === "default");
  }, []);

  async function turnOn() {
    if (!publicKey) return;
    try {
      if ((await Notification.requestPermission()) !== "granted") {
        setCanAsk(false);
        return;
      }
      await navigator.serviceWorker.register("/sw.js");
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: toBytes(publicKey),
      });
      const { endpoint, keys } = subscription.toJSON();
      await api.post("/notifications/push-subscriptions", { endpoint, keys });
      setCanAsk(false);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  if (!publicKey || !canAsk) return null;
  return (
    <section className="flex flex-wrap items-center gap-4 rounded-[2rem] bg-white p-5">
      <Icon name="bell" className="animate-sway size-10 text-hibiscus" />
      <p className="flex-1 basis-52">
        <b>Get a reminder at dose time.</b> {problem || "Your phone will ask for permission."}
      </p>
      <Button onClick={turnOn}>Turn on reminders</Button>
    </section>
  );
}
