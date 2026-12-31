"use client";

/** The road from hospital to well again. An auto drives you to the next stop. */

import { animate, motion, useMotionValue, useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";
import { formatDay, formatTime } from "@/lib/format";
import type { Visit } from "@/lib/types";
import { Auto } from "./art/auto";

const WIDTH = 400;
const STOP_GAP = 165;
const LEFT = 90;
const RIGHT = 310;
/** A little before the next stop, where the road is clear of labels. */
const HALF_WAY = 0.62;

interface Stop {
  id: string;
  title: string;
  detail: string;
  isDone: boolean;
  isUnconfirmed: boolean;
}

function stopColor(stop: Stop): string {
  if (stop.isUnconfirmed) return "#d61f5c";
  return stop.isDone ? "#0c7c45" : "#ffb91d";
}

function buildRoad(count: number) {
  const points = Array.from({ length: count }, (_, index) => ({
    x: index % 2 ? RIGHT : LEFT,
    y: 80 + index * STOP_GAP,
  }));
  const path = points.reduce((road, point, index) => {
    const before = points[index - 1];
    if (!before) return `M${point.x} ${point.y}`;
    const middle = (before.y + point.y) / 2;
    return `${road} C${before.x} ${middle} ${point.x} ${middle} ${point.x} ${point.y}`;
  }, "");
  return { points, path, height: 80 + (count - 1) * STOP_GAP + 90 };
}

export function VisitRoad({ visits }: { visits: Visit[] }) {
  const stops: Stop[] = [
    {
      id: "home",
      title: "Home again",
      detail: "The journey starts",
      isDone: true,
      isUnconfirmed: false,
    },
    ...visits.map((visit) => ({
      id: visit.id,
      title: visit.title,
      detail: `${formatDay(visit.starts_at)}, ${formatTime(visit.starts_at)}`,
      isDone: visit.is_done,
      isUnconfirmed: visit.is_unconfirmed,
    })),
  ];
  const { points, path, height } = buildRoad(stops.length);
  const lastPassed = stops.findLastIndex((stop) => stop.isDone || stop.isUnconfirmed);
  const isFinished = lastPassed === stops.length - 1;
  const target = isFinished ? lastPassed : lastPassed + HALF_WAY;

  const road = useRef<SVGPathElement>(null);
  const x = useMotionValue(points[0]!.x);
  const y = useMotionValue(points[0]!.y);
  const wantsLessMotion = useReducedMotion();

  useEffect(() => {
    const line = road.current;
    if (!line || stops.length < 2) return;
    const length = line.getTotalLength();
    const place = (share: number) => {
      const point = line.getPointAtLength(length * share);
      x.set(point.x);
      y.set(point.y);
    };
    const end = target / (stops.length - 1);
    if (wantsLessMotion) {
      place(end);
      return;
    }
    const drive = animate(0, end, {
      duration: 2.6,
      ease: "easeInOut",
      onUpdate: place,
    });
    return () => drive.stop();
  }, [path, target, stops.length, wantsLessMotion, x, y]);

  return (
    <div
      className="relative mx-auto w-full max-w-md lg:col-start-1 lg:row-span-2 lg:row-start-1"
      style={{ aspectRatio: `${WIDTH} / ${height}` }}
    >
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="absolute inset-0 size-full"
        fill="none"
        aria-hidden
      >
        <path d={path} stroke="#2a1033" strokeWidth="46" strokeLinecap="round" />
        <path ref={road} d={path} stroke="#fff" strokeWidth="4" strokeDasharray="16 16" />
        {points.map((point, index) => (
          <g key={stops[index]!.id} transform={`translate(${point.x} ${point.y})`}>
            <circle r="25" fill="#fff" />
            <circle r="19" fill={stopColor(stops[index]!)} />
            {stops[index]!.isUnconfirmed && (
              <text y="9" textAnchor="middle" fill="#fff" fontSize="26" fontWeight="800">
                ?
              </text>
            )}
            {stops[index]!.isDone && (
              <path
                d="M-9 0l6 7L9-7"
                stroke="#fff"
                strokeWidth="5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}
          </g>
        ))}
      </svg>
      <ol>
        {stops.map((stop, index) => {
          const point = points[index]!;
          const isLeft = point.x === LEFT;
          return (
            <li
              key={stop.id}
              className={`absolute w-[52%] -translate-y-1/2 ${isLeft ? "left-[32%]" : "right-[32%] text-right"}`}
              style={{ top: `${(point.y / height) * 100}%` }}
            >
              <span className="inline-block rounded-2xl bg-white px-3 py-2 text-left">
                <b className="block font-display text-xl leading-tight">{stop.title}</b>
                <span className="block text-base leading-tight">{stop.detail}</span>
              </span>
            </li>
          );
        })}
      </ol>
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="pointer-events-none absolute inset-0 size-full"
        aria-hidden
      >
        <motion.g style={{ x, y }}>
          <g transform="translate(-52 -62)">
            <Auto width={104} height={72} />
          </g>
        </motion.g>
      </svg>
    </div>
  );
}
