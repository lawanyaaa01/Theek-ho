"use client";

import { motion } from "motion/react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { Button, ErrorNote, Loading, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Choices } from "@/components/ui/choices";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import { formatDay, formatTime, roleNames, timeAgo } from "@/lib/format";
import type { AccessEntry, CareLink, Invite } from "@/lib/types";
import { useApi } from "@/lib/use-api";

type Helper = "family" | "doctor" | "staff";
const helpers: { value: Helper; label: string }[] = [
  { value: "family", label: "Family" },
  { value: "doctor", label: "Doctor" },
  { value: "staff", label: "Hospital or clinic desk" },
];
type Length = "1" | "30" | "always";
const lengths: { value: Length; label: string }[] = [
  { value: "1", label: "1 day, for one visit" },
  { value: "30", label: "30 days" },
  { value: "always", label: "Until I stop it" },
];

function WhoLooked() {
  const { data: views = [] } = useApi<AccessEntry[]>("/care/views");
  return (
    <section className="rounded-[2rem] bg-white p-6 text-ink md:col-span-2">
      <h2 className="text-3xl">Who looked, and at what</h2>
      <p>We write down every time someone opens your information.</p>
      <ul className="mt-2 divide-y-2 divide-ink/10">
        {views.map((view) => (
          <li
            key={view.viewed_at + view.what}
            className="flex flex-wrap justify-between gap-x-4 py-2"
          >
            <span>
              <b>{view.name}</b> {view.role && `(${roleNames[view.role].toLowerCase()})`} opened{" "}
              {view.what}
            </span>
            <span>{timeAgo(view.viewed_at)}</span>
          </li>
        ))}
        {views.length === 0 && <li className="py-2">Nobody yet.</li>}
      </ul>
    </section>
  );
}

export default function SharePage() {
  const { data: links, error, mutate } = useApi<CareLink[]>("/care/links");
  const [invite, setInvite] = useState<Invite | null>(null);
  const [helper, setHelper] = useState<Helper>("doctor");
  const [length, setLength] = useState<Length>("1");
  const [problem, setProblem] = useState("");

  async function run<T>(action: Promise<T>, onDone: (result: T) => void) {
    setProblem("");
    try {
      onDone(await action);
    } catch (failure) {
      setProblem(messageOf(failure));
    }
  }

  return (
    <Room color="bg-leaf text-white">
      <Wide>
        <PageTitle
          title="Who can see this?"
          text="Only the people on this list. You can stop at any time."
        />
        {(problem || error) && <ErrorNote message={problem || messageOf(error)} />}
        <div className="mt-2 grid grid-cols-1 items-start gap-6 md:grid-cols-2">
          <section className="rounded-[2rem] bg-white p-6 text-ink">
            <h2 className="text-3xl">Invite someone</h2>
            <p className="mt-1">
              They scan the picture or type the code. It works once, for 24 hours.
            </p>
            <div className="mt-4 space-y-4">
              <Choices
                label="Who is it for?"
                options={helpers}
                value={helper}
                onChange={setHelper}
              />
              <Choices
                label="How long can they see it?"
                options={lengths}
                value={length}
                onChange={setLength}
              />
              <Button
                className="w-full"
                onClick={() =>
                  run(
                    api.post<Invite>("/care/invites", {
                      role: helper,
                      access_days: length === "always" ? null : Number(length),
                    }),
                    setInvite,
                  )
                }
              >
                <Icon name="people" />
                Make a code
              </Button>
            </div>
            {invite && (
              <motion.div
                key={invite.code}
                role="status"
                initial={{ scale: 0.8 }}
                animate={{ scale: 1 }}
                className="mt-5 rounded-3xl bg-hibiscus p-5 text-center text-white"
              >
                <p>Code for: {roleNames[invite.role].toLowerCase()}</p>
                <p className="font-display text-5xl font-extrabold tracking-[0.12em]">
                  {invite.code}
                </p>
                <div className="mx-auto my-3 w-fit rounded-2xl bg-white p-3">
                  <QRCodeSVG
                    value={`${window.location.origin}/care?code=${invite.code}`}
                    size={150}
                    title="Invite code"
                  />
                </div>
                <p>Works until {formatTime(invite.expires_at)} tomorrow</p>
              </motion.div>
            )}
          </section>
          <section className="rounded-[2rem] bg-white p-6 text-ink">
            <h2 className="text-3xl">On your list</h2>
            {!links && !error && <Loading />}
            {links?.length === 0 && <p>Nobody yet. Only you can see your page.</p>}
            <ul className="mt-2 divide-y-2 divide-ink/10">
              {links?.map((link) => (
                <li key={link.id} className="flex items-center justify-between gap-3 py-3">
                  <span>
                    <b className="block text-xl">{link.name}</b>
                    {[roleNames[link.role], link.workplace].filter(Boolean).join(", ")}
                    <span className="block">
                      {link.expires_at
                        ? `Until ${formatDay(link.expires_at)}, ${formatTime(link.expires_at)}`
                        : "Until you stop it"}
                    </span>
                  </span>
                  <Button
                    color="plain"
                    className="text-hibiscus"
                    onClick={() => run(api.delete(`/care/links/${link.id}`), () => mutate())}
                  >
                    Remove
                  </Button>
                </li>
              ))}
            </ul>
          </section>
          <WhoLooked />
        </div>
      </Wide>
    </Room>
  );
}
