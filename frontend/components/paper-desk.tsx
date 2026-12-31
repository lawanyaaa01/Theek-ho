"use client";

import { motion } from "motion/react";
import { useRef, useState } from "react";
import { api, messageOf } from "@/lib/api";
import type { Paper, PaperSaved } from "@/lib/types";
import { useApi } from "@/lib/use-api";
import { CheckPaper } from "./check-paper";
import { Button, ButtonLink, ErrorNote } from "./ui/basics";
import { Icon } from "./ui/icons";

const CHECK_EVERY_MS = 2000;

function PaperDrawing({ isReading }: { isReading: boolean }) {
  return (
    <div aria-hidden className="relative mx-auto w-56 max-w-full">
      <svg viewBox="0 0 220 280" fill="none" className="w-full">
        <path
          d="M14 10H172L208 46V270H14Z"
          fill="#fff"
          stroke="#2a1033"
          strokeWidth="5"
          strokeLinejoin="round"
        />
        <path d="M172 10V46H208" stroke="#2a1033" strokeWidth="5" strokeLinejoin="round" />
        <path d="M44 44h70" stroke="#d61f5c" strokeWidth="12" strokeLinecap="round" />
        <path
          d="M44 82h132M44 106h96M44 150h132M44 174h112M44 198h124M44 236h66"
          stroke="#b9a7c4"
          strokeWidth="8"
          strokeLinecap="round"
        />
        <path d="M140 240q14-22 22-4t22-8" stroke="#2d6cdf" strokeWidth="5" strokeLinecap="round" />
      </svg>
      {isReading && (
        <motion.div
          className="absolute inset-x-0 h-3 rounded-full bg-tangerine"
          animate={{ top: ["6%", "92%", "6%"] }}
          transition={{ duration: 2.6, repeat: Infinity, ease: "easeInOut" }}
        />
      )}
    </div>
  );
}

interface PaperDeskProps {
  /** "me" for the patient, or the patient's id for hospital staff. */
  patientId: string;
  /** Opens a paper that is already waiting, for example for a doctor's decision. */
  openPaperId?: string;
  canDecide?: boolean;
  onSaved: (result: PaperSaved) => void;
}

/** Send a photo or PDF, wait while it is read, then check every line. */
export function PaperDesk({ patientId, openPaperId, canDecide = false, onSaved }: PaperDeskProps) {
  const base = `/patients/${patientId}/papers`;
  const [paperId, setPaperId] = useState(openPaperId ?? null);
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const { data: paper, error } = useApi<Paper>(paperId ? `${base}/${paperId}` : null, {
    refreshInterval: (data) => (!data || data.status === "reading" ? CHECK_EVERY_MS : 0),
  });
  const isReading =
    isSending || paper?.status === "reading" || Boolean(paperId && !paper && !error);

  async function start(send: () => Promise<Paper>) {
    setIsSending(true);
    setProblem("");
    try {
      setPaperId((await send()).id);
    } catch (failure) {
      setProblem(messageOf(failure));
    }
    setIsSending(false);
  }

  if (paper?.reading) {
    return (
      <CheckPaper
        key={paper.id}
        patientId={patientId}
        paper={paper}
        canDecide={canDecide}
        onSaved={onSaved}
      />
    );
  }

  return (
    <div className="grid grid-cols-1 items-center gap-8 rounded-[2.5rem] bg-marigold text-ink p-6 sm:p-10 md:grid-cols-[1fr_1.3fr]">
      <PaperDrawing isReading={isReading} />
      <div className="space-y-4">
        {isReading ? (
          <div role="status">
            <h2 className="text-4xl">Reading the paper</h2>
            <p>This can take up to a minute. You can keep this page open.</p>
          </div>
        ) : (
          <>
            {paper?.status === "failed" && <ErrorNote message={paper.problem ?? ""} />}
            {error && <ErrorNote message={messageOf(error)} />}
            {problem && <ErrorNote message={problem} />}
            <h2 className="text-4xl">Add it now</h2>
            <p>Put the paper flat, in good light, with all four corners in the picture.</p>
            <input
              ref={fileInput}
              type="file"
              accept="image/jpeg,image/png,application/pdf"
              className="sr-only"
              aria-label="Prescription or discharge paper"
              tabIndex={-1}
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) void start(() => api.upload(base, "file", file));
                event.target.value = "";
              }}
            />
            <Button className="min-h-16 w-full text-xl" onClick={() => fileInput.current?.click()}>
              <Icon name="camera" />
              Photo or PDF, up to 4 MB
            </Button>
            <Button
              color="white"
              className="w-full"
              onClick={() => start(() => api.post(`${base}/sample`))}
            >
              <Icon name="file" />
              Use a made-up sample paper
            </Button>
            {patientId === "me" && (
              <ButtonLink href="/medicines" color="plain" className="w-full">
                I will type it myself
              </ButtonLink>
            )}
            <p className="text-base">
              Gemini reads the paper. While this app uses Gemini’s free plan, use made-up papers
              only: Google may use what is sent, and people may read it.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
