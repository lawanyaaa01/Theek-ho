/** The sky over home. It follows the real time of day, and so does the sun or moon. */

import type { ReactNode } from "react";

const STARS = [
  [8, 18], [16, 42], [27, 12], [38, 30], [52, 10], [61, 34], [72, 16], [83, 40], [92, 22], [45, 48],
] as const; // prettier-ignore

type Part = "morning" | "afternoon" | "evening" | "night";

const skies: Record<Part, { sky: string; hill: string; far: string; text: string }> = {
  morning: { sky: "#ffcf6b", hill: "#35b56a", far: "#ff9e5e", text: "#2a1033" },
  afternoon: {
    sky: "#6fd0ff",
    hill: "#35b56a",
    far: "#8fdc9f",
    text: "#2a1033",
  },
  evening: { sky: "#ff8a5c", hill: "#5a2a9c", far: "#d61f5c", text: "#2a1033" },
  night: { sky: "#241447", hill: "#150b2e", far: "#3b2272", text: "#ffffff" },
};

export function partOfDay(hour: number): Part {
  if (hour >= 5 && hour < 12) return "morning";
  if (hour >= 12 && hour < 17) return "afternoon";
  if (hour >= 17 && hour < 19) return "evening";
  return "night";
}

/** 0 at rise and 1 at set, for the sun (6 to 19) or the moon (19 to 6). */
function progress(hour: number): number {
  const isSunUp = hour >= 6 && hour < 19;
  if (isSunUp) return (hour - 6) / 13;
  return ((hour + 24 - 19) % 24) / 11;
}

function Cloud({ top, delay, scale }: { top: number; delay: number; scale: number }) {
  return (
    <svg
      viewBox="0 0 120 50"
      aria-hidden
      className="animate-drift absolute -left-40 w-32"
      style={{ top: `${top}%`, animationDelay: `${delay}s`, scale }}
    >
      <path
        d="M20 46a16 16 0 0 1 4-31 26 26 0 0 1 48-3 18 18 0 0 1 28 34Z"
        fill="#fff"
        opacity="0.85"
      />
    </svg>
  );
}

export function Sky({ hour, children }: { hour: number; children: ReactNode }) {
  const part = partOfDay(hour);
  const colors = skies[part];
  const isNight = part === "night";
  const isMoon = hour >= 19 || hour < 6;
  const t = progress(hour);
  const left = 8 + t * 84;
  const top = 62 - Math.sin(t * Math.PI) * 46;

  return (
    <section
      className="relative overflow-hidden transition-colors duration-1000"
      style={{ background: colors.sky, color: colors.text }}
    >
      {isNight &&
        STARS.map(([x, y], index) => (
          <span
            key={x}
            aria-hidden
            className="animate-twinkle absolute size-1.5 rounded-full bg-white"
            style={{
              left: `${x}%`,
              top: `${y}%`,
              animationDelay: `${index * 0.3}s`,
            }}
          />
        ))}
      {!isNight && (
        <>
          <Cloud top={14} delay={-12} scale={1} />
          <Cloud top={30} delay={-41} scale={0.7} />
        </>
      )}
      <svg
        viewBox="0 0 100 100"
        aria-hidden
        className="absolute size-20 -translate-x-1/2 -translate-y-1/2 sm:size-28"
        style={{ left: `${left}%`, top: `${top}%` }}
      >
        {isMoon ? (
          <>
            <circle cx="50" cy="50" r="34" fill="#fff3c4" />
            <circle cx="40" cy="42" r="6" fill="#ecdca0" />
            <circle cx="60" cy="60" r="8" fill="#ecdca0" />
            <circle cx="58" cy="36" r="4" fill="#ecdca0" />
          </>
        ) : (
          <>
            <g className="animate-spin-slow" style={{ transformOrigin: "50px 50px" }}>
              {Array.from({ length: 12 }, (_, index) => (
                <path
                  key={index}
                  d="M46 14L50 2 54 14Z"
                  fill="#fff"
                  transform={`rotate(${index * 30} 50 50)`}
                />
              ))}
            </g>
            <circle cx="50" cy="50" r="28" fill="#ffb91d" stroke="#fff" strokeWidth="5" />
          </>
        )}
      </svg>
      <svg
        viewBox="0 0 800 120"
        preserveAspectRatio="none"
        aria-hidden
        className="absolute inset-x-0 bottom-0 h-24 w-full"
      >
        <path d="M0 70Q120 10 260 62T540 48 800 66V120H0Z" fill={colors.far} />
        <path d="M0 96Q160 52 340 90T660 84 800 96V120H0Z" fill={colors.hill} />
      </svg>
      <div className="relative">{children}</div>
    </section>
  );
}
