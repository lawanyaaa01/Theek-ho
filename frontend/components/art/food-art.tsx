/** Hand-drawn foods, seen from above where a thali would show them that way. */

import type { ReactNode } from "react";

function Katori({ fill, children }: { fill: string; children?: ReactNode }) {
  return (
    <>
      <circle cx="50" cy="50" r="46" fill="#8b98a5" />
      <circle cx="50" cy="50" r="44" fill="#eef2f5" />
      <circle cx="50" cy="50" r="38" fill="#a7b3be" />
      <circle cx="50" cy="51" r="36" fill={fill} />
      {children}
      <path d="M17 34A38 38 0 0 1 40 13" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
    </>
  );
}

function Glass({ fill, top, children }: { fill: string; top: string; children?: ReactNode }) {
  return (
    <>
      <ellipse cx="50" cy="91" rx="26" ry="5" fill="#2a1033" opacity="0.15" />
      <path d="M24 14H76L69 90H31Z" fill="#f4fbff" stroke="#8b98a5" strokeWidth="2.5" />
      <path d="M27 28H73L67.500 87H32.500Z" fill={fill} />
      <ellipse cx="50" cy="28" rx="23" ry="5" fill={top} />
      <path d="M34 36L38 78" stroke="#fff" strokeWidth="4" strokeLinecap="round" opacity="0.55" />
      {children}
    </>
  );
}

function CitrusSlice({ rind, flesh, line }: { rind: string; flesh: string; line: string }) {
  return (
    <>
      <circle cx="50" cy="50" r="44" fill={rind} />
      <circle cx="50" cy="50" r="38" fill="#fff6e8" />
      {Array.from({ length: 9 }, (_, index) => (
        <path
          key={index}
          d="M50 47L40.500 19Q50 13 59.500 19Z"
          fill={flesh}
          stroke={line}
          strokeWidth="1"
          strokeLinejoin="round"
          transform={`rotate(${index * 40} 50 50)`}
        />
      ))}
      <circle cx="50" cy="50" r="4" fill="#fff6e8" />
    </>
  );
}

function Coriander({ x, y }: { x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`} fill="#2f9e4f">
      <circle cx="-3" r="3.200" />
      <circle cx="3" r="3.200" />
      <circle cy="-4" r="3.200" />
    </g>
  );
}

function Cubes({ fill, edge }: { fill: string; edge: string }) {
  return (
    <g fill={fill} stroke={edge} strokeWidth="1.5" strokeLinejoin="round">
      <rect x="30" y="34" width="17" height="15" rx="3" transform="rotate(-14 38 41)" />
      <rect x="54" y="30" width="16" height="15" rx="3" transform="rotate(12 62 37)" />
      <rect x="37" y="58" width="17" height="15" rx="3" transform="rotate(8 45 65)" />
      <rect x="61" y="54" width="15" height="14" rx="3" transform="rotate(-20 68 61)" />
    </g>
  );
}

const CHICKPEAS = [
  [34, 36], [52, 30], [67, 41], [28, 54], [46, 48], [62, 58], [40, 68], [57, 73], [73, 60],
] as const; // prettier-ignore
const RICE_GRAINS = Array.from({ length: 34 }, (_, index) => {
  const angle = index * 2.4;
  const distance = 6.2 * Math.sqrt(index);
  return {
    x: Math.round(50 + Math.cos(angle) * distance),
    y: Math.round(50 + Math.sin(angle) * distance),
    turn: (index * 47) % 180,
  };
});

const drawings: Record<string, ReactNode> = {
  dal: (
    <Katori fill="#f5b81c">
      <path
        d="M30 48c8-12 30-14 40 2M34 64c10 6 24 5 32-3"
        stroke="#ffdd6e"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <path d="M40 42c7-7 17-7 23-2" stroke="#d3222a" strokeWidth="5" strokeLinecap="round" />
      <path d="M62 40l5-3" stroke="#2f7d32" strokeWidth="3" strokeLinecap="round" />
      <Coriander x={40} y={60} />
      <Coriander x={64} y={62} />
      <circle cx="52" cy="54" r="2" fill="#5b3412" />
      <circle cx="58" cy="50" r="2" fill="#5b3412" />
    </Katori>
  ),
  palak: (
    <Katori fill="#2f7d3b">
      <path
        d="M28 44c14-10 32-10 44 0M30 62c12 9 28 9 40 0"
        stroke="#57a85c"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <path d="M36 52c8-7 20 9 29 0" stroke="#fdf6e3" strokeWidth="4" strokeLinecap="round" />
      <circle cx="44" cy="38" r="3" fill="#d3222a" />
      <circle cx="62" cy="68" r="3" fill="#d3222a" />
    </Katori>
  ),
  paneer: (
    <Katori fill="#e2581f">
      <path d="M28 52c10-14 34-16 44 0" stroke="#f78a4a" strokeWidth="4" strokeLinecap="round" />
      <Cubes fill="#fffaf0" edge="#e9cfa2" />
      <Coriander x={51} y={52} />
    </Katori>
  ),
  chole: (
    <Katori fill="#8a4116">
      {CHICKPEAS.map(([x, y]) => (
        <g key={`${x}-${y}`}>
          <circle cx={x} cy={y} r="7.500" fill="#e5ad5c" stroke="#b97b2d" strokeWidth="1.500" />
          <path
            d={`M${x - 3} ${y - 3}q3-3 5 0`}
            stroke="#fbdca4"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </g>
      ))}
      <Coriander x={50} y={60} />
      <circle cx="35" cy="46" r="6" stroke="#f3d3ee" strokeWidth="2.500" fill="none" />
    </Katori>
  ),
  dahi: (
    <Katori fill="#fffdf6">
      <path
        d="M50 50c0-5 8-5 8 1s-11 10-17 3 0-19 11-19 21 10 18 21"
        stroke="#e8dcc0"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <circle cx="38" cy="68" r="1.800" fill="#d3222a" />
      <circle cx="43" cy="71" r="1.600" fill="#d3222a" />
      <circle cx="34" cy="63" r="1.500" fill="#5b3412" />
    </Katori>
  ),
  rice: (
    <>
      <circle cx="50" cy="52" r="42" fill="#e3e6e2" />
      <circle cx="50" cy="50" r="41" fill="#fffef9" />
      {RICE_GRAINS.map((grain) => (
        <ellipse
          key={`${grain.x}-${grain.y}`}
          cx={grain.x}
          cy={grain.y}
          rx="4.600"
          ry="1.700"
          fill="#fff"
          stroke="#cfd3c6"
          strokeWidth="0.900"
          transform={`rotate(${grain.turn} ${grain.x} ${grain.y})`}
        />
      ))}
      <circle cx="42" cy="38" r="3.500" fill="#4caf50" />
      <circle cx="61" cy="55" r="3.500" fill="#4caf50" />
      <circle cx="46" cy="66" r="3.500" fill="#4caf50" />
    </>
  ),
  roti: (
    <>
      <circle cx="53" cy="54" r="42" fill="#c8985a" />
      <circle cx="49" cy="49" r="43" fill="#f0cd92" stroke="#d9ac68" strokeWidth="2" />
      <g fill="#a8692c" opacity="0.8">
        <ellipse cx="36" cy="36" rx="7" ry="5" transform="rotate(-20 36 36)" />
        <ellipse cx="60" cy="30" rx="5" ry="4" />
        <ellipse cx="66" cy="54" rx="7" ry="5" transform="rotate(30 66 54)" />
        <ellipse cx="42" cy="64" rx="8" ry="5" transform="rotate(12 42 64)" />
        <circle cx="50" cy="47" r="3.500" />
        <circle cx="26" cy="52" r="3" />
      </g>
    </>
  ),
  egg: (
    <>
      <path
        d="M50 8c17 0 30 23 38 34 8 12 0 26-14 28-6 1-10 14-24 14S30 74 22 70C8 63 8 48 17 38 26 28 33 8 50 8Z"
        fill="#fffefa"
        stroke="#e4ded0"
        strokeWidth="2.500"
      />
      <circle cx="51" cy="47" r="18" fill="#ffb91d" />
      <path d="M41 41a13 13 0 0 1 9-7" stroke="#ffe08a" strokeWidth="4" strokeLinecap="round" />
    </>
  ),
  banana: (
    <>
      <path
        d="M20 18c-6 36 20 66 60 62 6-1 8-7 3-10C54 66 36 46 33 17c0-6-12-6-13 1Z"
        fill="#ffd23f"
        stroke="#d79b00"
        strokeWidth="2.500"
        strokeLinejoin="round"
      />
      <path d="M27 20c1 28 20 50 50 54" stroke="#f2b200" strokeWidth="3" strokeLinecap="round" />
      <path d="M20 18l2-9h8l2 8Z" fill="#7a5a1b" />
      <circle cx="83" cy="75" r="4" fill="#5b3412" />
    </>
  ),
  orange: <CitrusSlice rind="#ff8c1a" flesh="#ffa63d" line="#ffd9a0" />,
  grapefruit: <CitrusSlice rind="#ffb347" flesh="#f2545b" line="#ffb3b0" />,
  milk: <Glass fill="#ffffff" top="#f3f0e6" />,
  chai: (
    <Glass fill="#b9702f" top="#d79a5b">
      <path d="M41 28q9-5 18 0" stroke="#f0cfa0" strokeWidth="2.500" strokeLinecap="round" />
    </Glass>
  ),
  coffee: (
    <Glass fill="#5c3317" top="#c69a6b">
      <circle cx="44" cy="28" r="2" fill="#efdcbf" />
      <circle cx="55" cy="29" r="2.500" fill="#efdcbf" />
    </Glass>
  ),
  cranberry: (
    <Glass fill="#c4122f" top="#e8475f">
      <circle cx="58" cy="13" r="8" fill="#e01f3d" stroke="#a00d25" strokeWidth="2" />
    </Glass>
  ),
  alcohol: (
    <>
      <ellipse cx="50" cy="93" rx="26" ry="5" fill="#2a1033" opacity="0.15" />
      <path
        d="M42 6h16v20c0 8 11 11 11 24v38c0 3-2 5-5 5H36c-3 0-5-2-5-5V50c0-13 11-16 11-24Z"
        fill="#1f7a4d"
        stroke="#0d4f30"
        strokeWidth="2.500"
      />
      <rect x="31" y="54" width="38" height="24" fill="#fff3cd" />
      <path d="M38 62h24M38 70h16" stroke="#c95000" strokeWidth="3.500" strokeLinecap="round" />
      <rect x="40" y="3" width="20" height="8" rx="2" fill="#ffb91d" />
      <path d="M38 48v-4" stroke="#8ed3ae" strokeWidth="4" strokeLinecap="round" />
    </>
  ),
  lo_salt: (
    <>
      <ellipse cx="50" cy="92" rx="26" ry="5" fill="#2a1033" opacity="0.15" />
      <path
        d="M32 32h36l7 56H25Z"
        fill="#dff3ff"
        stroke="#6aa9c9"
        strokeWidth="2.500"
        strokeLinejoin="round"
      />
      <path d="M30 56h40l4 30H26Z" fill="#ffffff" />
      <path d="M30 32a20 20 0 0 1 40 0Z" fill="#8b98a5" />
      <g fill="#2a1033">
        <circle cx="42" cy="24" r="2" />
        <circle cx="50" cy="20" r="2" />
        <circle cx="58" cy="24" r="2" />
      </g>
      <text
        x="50"
        y="76"
        textAnchor="middle"
        fontSize="15"
        fontWeight="800"
        fill="#2a1033"
        fontFamily="Baloo 2"
      >
        K+
      </text>
    </>
  ),
};

export function FoodArt({ food, className = "" }: { food: string; className?: string }) {
  return (
    <svg viewBox="0 0 100 100" fill="none" aria-hidden className={className}>
      {drawings[food] ?? (
        <>
          <circle cx="50" cy="50" r="42" fill="#e9ddfb" />
          <text
            x="50"
            y="66"
            textAnchor="middle"
            fontSize="46"
            fontWeight="800"
            fill="#5a2a9c"
            fontFamily="Baloo 2"
          >
            ?
          </text>
        </>
      )}
    </svg>
  );
}

const HOT_FOODS = new Set(["dal", "palak", "paneer", "chole", "chai", "coffee", "rice"]);

export function Steam({ food }: { food: string }) {
  if (!HOT_FOODS.has(food)) return null;
  return (
    <svg
      viewBox="0 0 60 40"
      aria-hidden
      className="pointer-events-none absolute -top-[18%] left-1/2 w-3/5 -translate-x-1/2"
      fill="none"
      stroke="#fff"
      strokeWidth="5"
      strokeLinecap="round"
    >
      {[14, 30, 46].map((x, index) => (
        <path
          key={x}
          d={`M${x} 36c-6-7 6-11 0-19`}
          className="animate-steam"
          style={{
            animationDelay: `${index * 0.8}s`,
            transformBox: "fill-box",
          }}
        />
      ))}
    </svg>
  );
}
