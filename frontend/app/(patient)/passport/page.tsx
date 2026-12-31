"use client";

import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { PassportView } from "@/components/passport-view";
import { Button, ButtonLink, ErrorNote, PageTitle, Room, Wide } from "@/components/ui/basics";
import { Icon } from "@/components/ui/icons";
import { api, messageOf } from "@/lib/api";
import { useApi } from "@/lib/use-api";

function EmergencyCardPanel() {
  const { data, mutate } = useApi<{ token: string | null }>("/emergency-card");
  const [problem, setProblem] = useState("");
  const link = data?.token ? `${window.location.origin}/emergency/${data.token}` : null;

  async function change(action: () => Promise<unknown>) {
    setProblem("");
    try {
      await action();
      await mutate();
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <section className="mb-6 grid grid-cols-1 items-center gap-6 rounded-[2rem] bg-hibiscus p-6 text-white md:grid-cols-[1fr_auto]">
      <div>
        <h2 className="text-4xl">Emergency card</h2>
        <p className="mt-1 text-xl">
          If you cannot speak, a helper scans this and sees your blood group, allergies, medicines
          and who to call. Not your address or papers.
        </p>
        <p className="mt-2">
          Anyone with the code can open it, so keep it in your wallet. Every opening is written down
          for you.
        </p>
        {problem && <ErrorNote message={problem} />}
        <div className="no-print mt-4 flex flex-wrap gap-2">
          {link ? (
            <>
              <ButtonLink href={link} target="_blank" color="white">
                See what a helper sees
              </ButtonLink>
              <Button onClick={() => change(() => api.post("/emergency-card"))}>
                Lost it? Make a new code
              </Button>
              <Button color="plain" onClick={() => change(() => api.delete("/emergency-card"))}>
                Switch it off
              </Button>
            </>
          ) : (
            <Button color="white" onClick={() => change(() => api.post("/emergency-card"))}>
              <Icon name="plus" />
              Make my emergency card
            </Button>
          )}
        </div>
      </div>
      {link && (
        <div className="mx-auto rounded-3xl bg-white p-4 text-center text-ink">
          <QRCodeSVG value={link} size={168} title="Emergency card code" />
          <b className="mt-2 block">In an emergency, scan me</b>
        </div>
      )}
    </section>
  );
}

export default function PassportPage() {
  return (
    <Room color="bg-teal text-white">
      <Wide>
        <PageTitle
          title="Health passport"
          text="Your history goes with you, from hospital to hospital. You choose who sees it."
        />
        <EmergencyCardPanel />
        <PassportView patientId="me" />
        <ButtonLink href="/share" color="marigold" className="no-print mt-6">
          <Icon name="people" />
          Show it to a doctor or hospital
        </ButtonLink>
      </Wide>
    </Room>
  );
}
