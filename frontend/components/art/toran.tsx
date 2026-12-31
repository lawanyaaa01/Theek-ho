/** The marigold and mango-leaf garland that hangs over a doorway in many Indian homes. */

const FLOWER_COLORS = ["#ffb91d", "#ff7a2f"];
const PETALS = Array.from({ length: 10 }, (_, index) => index * 36);

function Marigold({ color, x, y }: { color: string; x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      {PETALS.map((angle) => (
        <ellipse
          key={angle}
          cx="0"
          cy="-8"
          rx="5"
          ry="7"
          fill={color}
          stroke="#c95000"
          strokeWidth="0.8"
          transform={`rotate(${angle})`}
        />
      ))}
      <circle r="6" fill="#ffd968" stroke="#c95000" strokeWidth="0.8" />
      <circle r="2.4" fill="#ff7a2f" />
    </g>
  );
}

function Strand({ index }: { index: number }) {
  const isLong = index % 2 === 0;
  const color = FLOWER_COLORS[index % 2]!;
  return (
    <svg
      viewBox="0 0 60 120"
      className="animate-sway -mx-1 w-[60px] shrink-0"
      style={{ animationDelay: `${(index % 5) * -0.55}s` }}
    >
      <path d="M30 0V22" stroke="#0c7c45" strokeWidth="3" />
      <path d="M30 18C16 30 12 56 30 82 48 56 44 30 30 18Z" fill="#0c7c45" />
      <path d="M30 22V78" stroke="#35b56a" strokeWidth="1.6" />
      <path
        d="M30 34l-8-5M30 34l8-5M30 46l-10-6M30 46l10-6M30 58l-8-6M30 58l8-6"
        stroke="#35b56a"
        strokeWidth="1.2"
      />
      <Marigold color={color} x={30} y={14} />
      {isLong && <Marigold color={FLOWER_COLORS[(index + 1) % 2]!} x={30} y={92} />}
    </svg>
  );
}

export function Toran({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={`pointer-events-none flex h-[92px] justify-center overflow-hidden ${className}`}
    >
      {Array.from({ length: 36 }, (_, index) => (
        <Strand key={index} index={index} />
      ))}
    </div>
  );
}
