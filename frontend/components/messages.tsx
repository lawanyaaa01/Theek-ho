"use client";

/** The bell: messages from reminders, doctors and family. */

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { formatDay, formatTime } from "@/lib/format";
import type { Message } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { Icon } from "./ui/icons";

const CHECK_EVERY_MS = 60_000;

export function Messages() {
  const [isOpen, setIsOpen] = useState(false);
  const { data: messages = [], mutate } = useApi<Message[]>("/notifications", {
    refreshInterval: CHECK_EVERY_MS,
  });
  const unread = messages.filter((message) => !message.read_at).length;

  async function toggle() {
    setIsOpen(!isOpen);
    if (!isOpen && unread > 0) {
      await api.post("/notifications/read");
      await mutate();
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-expanded={isOpen}
        aria-label={unread ? `Messages, ${unread} new` : "Messages"}
        className="steady-size relative grid size-12 place-items-center rounded-2xl hover:bg-ink/8"
      >
        <Icon name="bell" className={`size-7 ${unread ? "animate-sway" : ""}`} />
        {unread > 0 && (
          <span className="absolute right-1 top-1 grid size-5 place-items-center rounded-full bg-hibiscus text-xs font-bold text-white">
            {unread}
          </span>
        )}
      </button>
      {isOpen && (
        <div className="absolute right-0 top-14 z-50 max-h-96 w-[min(22rem,88vw)] overflow-y-auto rounded-3xl border-2 border-ink bg-white p-2 text-ink">
          {messages.length === 0 && <p className="p-4">No messages yet.</p>}
          {messages.map((message) => (
            <Link
              key={message.id}
              href={message.link}
              onClick={() => setIsOpen(false)}
              className="block rounded-2xl p-3 hover:bg-marigold-light"
            >
              <b className="block">{message.title}</b>
              <span className="block">{message.body}</span>
              <span className="text-base text-ink-soft">
                {formatDay(message.created_at)}, {formatTime(message.created_at)}
              </span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
