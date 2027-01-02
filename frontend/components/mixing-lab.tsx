"use client";

/** Two medicines slide together. What happens in the middle shows how careful to be. */

import { motion, useAnimationControls } from "motion/react";
import { useState } from "react";
import { api, messageOf } from "@/lib/api";
import type { Pair, PairLevel } from "@/lib/types";
import { pairLooks } from "@/lib/verdicts";
import { Capsule } from "./art/capsule";
import { Button, ErrorNote, Field, SourceLink } from "./ui/basics";

const FIRST_COLOR = "#ffb91d";
const SECOND_COLOR = "#6fd0ff";
/** How close the capsules get, in percent of the stage. 50 is the middle. */
const meetingPoint: Record<PairLevel, number> = {
  serious: 37,
  ask: 30,
  gap: 20,
  mild: 35,
  none_listed: 35,
  unknown: 26,
};
const moods = {
  serious: "cross",
  ask: "worried",
  gap: "worried",
  unknown: "worried",
  mild: "calm",
  none_listed: "calm",
} as const;

function Burst() {
  return (
    <motion.svg
      viewBox="0 0 200 200"
      className="absolute left-1/2 top-1/2 w-52 sm:w-72"
      initial={{ scale: 0, rotate: -40, x: "-50%", y: "-50%" }}
      animate={{ scale: [0, 1.25, 1], rotate: 0, x: "-50%", y: "-50%" }}
      transition={{ duration: 0.45 }}
      aria-hidden
    >
      <path
        d="M100 4l18 44 40-30-14 48 52-4-42 32 42 30-52-2 14 48-40-32-18 46-18-46-40 32 14-48-52 2 42-30L4 62l52 4L42 18l40 30Z"
        fill="#fff"
      />
      <path
        d="M100 34l12 30 27-20-9 32 35-3-28 21 28 20-35-1 9 32-27-21-12 31-12-31-27 21 9-32-35 1 28-20-28-21 35 3-9-32 27 20Z"
        fill="#ffb91d"
      />
    </motion.svg>
  );
}

function Middle({ level }: { level: PairLevel }) {
  if (level === "serious") return <Burst />;
  const marks: Record<Exclude<PairLevel, "serious">, string> = {
    ask: "?",
    gap: "↔",
    unknown: "?",
    mild: "✓",
    none_listed: "✓",
  };
  return (
    <motion.span
      initial={{ scale: 0, x: "-50%", y: "-50%" }}
      animate={{ scale: 1, x: "-50%", y: "-50%" }}
      transition={{ type: "spring", stiffness: 260, damping: 12 }}
      className="absolute left-1/2 top-1/2 z-10 grid size-16 place-items-center rounded-full border-4 border-white font-display text-4xl font-extrabold leading-none"
      style={{
        background: pairLooks[level].color,
        color: pairLooks[level].text,
      }}
      aria-hidden
    >
      {marks[level]}
    </motion.span>
  );
}

interface MedicinePickerProps {
  id: string;
  label: string;
  value: string;
  names: string[];
  onChange: (name: string) => void;
}

/** Any medicine can be typed. Our own list only gives suggestions. */
function MedicinePicker({ id, label, value, names, onChange }: MedicinePickerProps) {
  return (
    <div className="min-w-0 flex-1">
      <Field
        id={id}
        label={label}
        value={value}
        maxLength={80}
        autoComplete="off"
        list={`${id}-names`}
        onFocus={(event) => event.target.select()}
        onChange={(event) => onChange(event.target.value)}
      />
      <datalist id={`${id}-names`}>
        {names.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
    </div>
  );
}

export function MixingLab({ names, myPairs }: { names: string[]; myPairs: Pair[] }) {
  const firstPair = myPairs[0];
  const [first, setFirst] = useState(firstPair?.first ?? names[0] ?? "");
  const [second, setSecond] = useState(firstPair?.second ?? names[1] ?? "");
  const [result, setResult] = useState<Pair | null>(null);
  const [isMixing, setIsMixing] = useState(false);
  const [problem, setProblem] = useState("");
  const leftCapsule = useAnimationControls();
  const rightCapsule = useAnimationControls();

  async function reset() {
    setResult(null);
    await Promise.all([leftCapsule.start({ left: "0%" }), rightCapsule.start({ right: "0%" })]);
  }

  async function mix(firstName: string, secondName: string) {
    setProblem("");
    setIsMixing(true);
    await reset();
    try {
      const answer = await api.post<Pair>("/safety/pairs/check", {
        first: firstName,
        second: secondName,
      });
      const stop = `${meetingPoint[answer.level] - 25}%`;
      const move = { duration: 0.7, ease: "easeIn" as const };
      await Promise.all([
        leftCapsule.start({ left: stop, transition: move }),
        rightCapsule.start({ right: stop, transition: move }),
      ]);
      setResult(answer);
      if (answer.level === "serious") {
        const bounce = { type: "spring", stiffness: 300, damping: 9 } as const;
        void leftCapsule.start({
          left: "0%",
          rotate: [0, -25, 0],
          transition: bounce,
        });
        void rightCapsule.start({
          right: "0%",
          rotate: [0, 25, 0],
          transition: bounce,
        });
      }
    } catch (error) {
      setProblem(messageOf(error));
    }
    setIsMixing(false);
  }

  function choose(setName: (name: string) => void, name: string) {
    setName(name);
    void reset();
  }

  const mood = result ? moods[result.level] : "calm";
  return (
    <div>
      {myPairs.length > 0 && (
        <div className="mb-5">
          <h3 className="text-2xl">Your own medicines have something to check</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {myPairs.map((pair) => (
              <li key={pair.first + pair.second}>
                <Button
                  color="white"
                  disabled={isMixing}
                  onClick={() => {
                    setFirst(pair.first);
                    setSecond(pair.second);
                    void mix(pair.first, pair.second);
                  }}
                >
                  {pair.first} + {pair.second}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <motion.div
        className="relative h-56 overflow-hidden rounded-[2rem] bg-ink sm:h-64"
        animate={result?.level === "serious" ? { x: [0, -12, 12, -9, 9, 0] } : { x: 0 }}
        transition={{ duration: 0.45 }}
      >
        <div className="absolute inset-x-5 inset-y-0">
          <motion.div
            className="absolute left-0 top-1/2 z-20 w-2/5 max-w-56 -translate-y-1/2"
            animate={leftCapsule}
          >
            <Capsule color={FIRST_COLOR} mood={mood} className="w-full" />
          </motion.div>
          <motion.div
            className="absolute right-0 top-1/2 z-20 w-2/5 max-w-56 -translate-y-1/2"
            animate={rightCapsule}
          >
            <Capsule color={SECOND_COLOR} mood={mood} className="w-full" />
          </motion.div>
          {result && <Middle key={result.first + result.second} level={result.level} />}
        </div>
      </motion.div>

      <div className="mt-4 flex gap-3">
        <MedicinePicker
          id="first-medicine"
          label="This one"
          value={first}
          names={names}
          onChange={(name) => choose(setFirst, name)}
        />
        <MedicinePicker
          id="second-medicine"
          label="and this one"
          value={second}
          names={names}
          onChange={(name) => choose(setSecond, name)}
        />
      </div>
      <Button
        color="marigold"
        className="mt-4 min-h-14 w-full text-xl"
        disabled={isMixing || !first.trim() || !second.trim()}
        onClick={() => mix(first, second)}
      >
        {isMixing ? "Mixing…" : "Can I take them together?"}
      </Button>
      {problem && (
        <div className="mt-4">
          <ErrorNote message={problem} />
        </div>
      )}
      <div aria-live="polite">
        {result && (
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-4 rounded-[2rem] border-4 border-white p-6"
            style={{
              background: pairLooks[result.level].color,
              color: pairLooks[result.level].text,
            }}
          >
            <h3 className="text-3xl">{pairLooks[result.level].label}</h3>
            <p className="mt-2">{result.why}</p>
            <p className="font-bold">{result.action}</p>
            {result.level !== "none_listed" && (
              <p className="mt-2">
                Already taking both? Do not stop on your own. Call your doctor.
              </p>
            )}
            {result.source && <SourceLink source={result.source} />}
          </motion.div>
        )}
      </div>
    </div>
  );
}