/** Tablets and capsules with friendly faces, used where two medicines meet. */

type Mood = "calm" | "worried" | "cross";

const mouths: Record<Mood, string> = {
  calm: "M56 38q9 8 18 0",
  worried: "M58 42q7-6 14 0",
  cross: "M56 43q9-9 18 0",
};

interface CapsuleProps {
  color: string;
  mood?: Mood;
  className?: string;
}

export function Capsule({ color, mood = "calm", className = "" }: CapsuleProps) {
  return (
    <svg viewBox="0 0 130 66" fill="none" aria-hidden className={className}>
      <rect
        x="3"
        y="3"
        width="124"
        height="60"
        rx="30"
        fill="#fff"
        stroke="#2a1033"
        strokeWidth="4"
      />
      <path d="M33 5H65V61H33A28 28 0 0 1 33 5Z" fill={color} />
      <path d="M65 5V61" stroke="#2a1033" strokeWidth="4" />
      <path d="M20 22q5-8 14-9" stroke="#fff" strokeWidth="5" strokeLinecap="round" opacity="0.8" />
      <g transform="translate(20 0)">
        <circle cx="58" cy="28" r="4" fill="#2a1033" />
        <circle cx="74" cy="28" r="4" fill="#2a1033" />
        {mood === "cross" && (
          <path
            d="M51 19l9 4M81 19l-9 4"
            stroke="#2a1033"
            strokeWidth="3.500"
            strokeLinecap="round"
          />
        )}
        <path d={mouths[mood]} stroke="#2a1033" strokeWidth="3.500" strokeLinecap="round" />
      </g>
    </svg>
  );
}
