"use client";

/** A line that draws itself, over a green band that shows where the numbers should be. */

import { motion } from "motion/react";
import { formatDate, formatDay } from "@/lib/format";
import type { Reading } from "@/lib/types";

const WIDTH = 600;
const HEIGHT = 280;
const EDGE = { left: 56, right: 16, top: 16, bottom: 38 };

export interface Line {
  name: string;
  color: string;
  pick: (reading: Reading) => number;
}

interface ReadingsChartProps {
  readings: Reading[];
  lines: Line[];
  band: { from: number; to: number; label: string };
}

export function ReadingsChart({ readings, lines, band }: ReadingsChartProps) {
  const inOrder = readings.toReversed();
  const numbers = inOrder.flatMap((reading) => lines.map((line) => line.pick(reading)));
  const lowest = Math.floor((Math.min(...numbers, band.from) - 8) / 10) * 10;
  const highest = Math.ceil((Math.max(...numbers, band.to) + 8) / 10) * 10;
  const times = inOrder.map((reading) => Date.parse(reading.measured_at));
  const firstTime = Math.min(...times);
  const timeRange = Math.max(Math.max(...times) - firstTime, 1);

  const x = (time: number) =>
    EDGE.left + ((time - firstTime) / timeRange) * (WIDTH - EDGE.left - EDGE.right);
  const y = (number: number) =>
    EDGE.top + (1 - (number - lowest) / (highest - lowest)) * (HEIGHT - EDGE.top - EDGE.bottom);
  const newest = inOrder.at(-1)!;

  return (
    <figure>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="w-full"
        role="img"
        aria-label={`${lines.map((line) => line.name).join(" and ")}, ${inOrder.length} readings since ${formatDay(inOrder[0]!.measured_at)}`}
      >
        <rect
          x={EDGE.left}
          y={y(band.to)}
          width={WIDTH - EDGE.left - EDGE.right}
          height={y(band.from) - y(band.to)}
          fill="#d3f3de"
        />
        {[lowest, Math.round((lowest + highest) / 2), highest].map((number) => (
          <g key={number}>
            <path
              d={`M${EDGE.left} ${y(number)}H${WIDTH - EDGE.right}`}
              stroke="#2a1033"
              strokeOpacity="0.15"
            />
            <text x={EDGE.left - 8} y={y(number) + 7} fontSize="22" textAnchor="end" fill="#5c4566">
              {number}
            </text>
          </g>
        ))}
        {lines.map((line) => (
          <g key={line.name}>
            <motion.path
              d={inOrder
                .map((reading, index) => {
                  const command = index === 0 ? "M" : "L";
                  return `${command}${x(times[index]!)} ${y(line.pick(reading))}`;
                })
                .join("")}
              fill="none"
              stroke={line.color}
              strokeWidth="4"
              strokeLinejoin="round"
              strokeLinecap="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 1.4, ease: "easeInOut" }}
            />
            {inOrder.map((reading, index) => (
              <circle
                key={reading.id}
                cx={x(times[index]!)}
                cy={y(line.pick(reading))}
                r="5"
                fill="#fff"
                stroke={line.color}
                strokeWidth="3"
              >
                <title>{`${formatDay(reading.measured_at)}: ${line.pick(reading)}`}</title>
              </circle>
            ))}
          </g>
        ))}
        <text x={EDGE.left} y={HEIGHT - 8} fontSize="22" fill="#5c4566">
          {formatDate(inOrder[0]!.measured_at)}
        </text>
        <text x={WIDTH - EDGE.right} y={HEIGHT - 8} fontSize="22" textAnchor="end" fill="#5c4566">
          {formatDate(newest.measured_at)}
        </text>
      </svg>
      <figcaption className="flex flex-wrap gap-x-4">
        {lines.length > 1 &&
          lines.map((line) => (
            <span key={line.name} className="flex items-center gap-2">
              <span className="h-1.5 w-6 rounded-full" style={{ background: line.color }} />
              {line.name}
            </span>
          ))}
        <span className="flex items-center gap-2">
          <span className="h-4 w-6 rounded bg-leaf-light" />
          {band.label}
        </span>
      </figcaption>
    </figure>
  );
}
