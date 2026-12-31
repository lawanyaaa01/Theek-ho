"use client";

/** Home in the middle, and each pharmacy where it really is: direction and distance. */

import { motion } from "motion/react";
import type { PharmacyMatch } from "@/lib/types";

const SIZE = 360;
const CENTRE = SIZE / 2;
const RADIUS = 145;

interface ShopRadarProps {
  home: { latitude: number; longitude: number };
  shops: PharmacyMatch[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function ShopRadar({ home, shops, selectedId, onSelect }: ShopRadarProps) {
  const farthest = Math.max(...shops.map((shop) => shop.distance_metres), 500);
  const place = (shop: PharmacyMatch) => {
    const north = shop.latitude - home.latitude;
    const east = (shop.longitude - home.longitude) * Math.cos((home.latitude * Math.PI) / 180);
    const angle = Math.atan2(north, east);
    const reach = 40 + (shop.distance_metres / farthest) * (RADIUS - 40);
    return {
      x: CENTRE + Math.cos(angle) * reach,
      y: CENTRE - Math.sin(angle) * reach,
    };
  };

  return (
    <svg
      viewBox={`0 0 ${SIZE} ${SIZE}`}
      className="w-full"
      aria-label="Pharmacies around your home"
    >
      <circle cx={CENTRE} cy={CENTRE} r={RADIUS + 25} fill="#0b6b3c" />
      {[1, 0.66, 0.33].map((part) => (
        <circle
          key={part}
          cx={CENTRE}
          cy={CENTRE}
          r={RADIUS * part}
          fill="none"
          stroke="#d3f3de"
          strokeOpacity="0.5"
          strokeWidth="2"
          strokeDasharray="4 8"
        />
      ))}
      <motion.circle
        cx={CENTRE}
        cy={CENTRE}
        fill="none"
        stroke="#ffb91d"
        strokeWidth="4"
        initial={{ r: 20, opacity: 0.9 }}
        animate={{ r: RADIUS + 20, opacity: 0 }}
        transition={{ duration: 2.8, repeat: Infinity, ease: "easeOut" }}
      />
      {shops.map((shop, index) => {
        const { x, y } = place(shop);
        const isSelected = shop.id === selectedId;
        return (
          <motion.g
            key={shop.id}
            role="button"
            tabIndex={0}
            aria-label={shop.name}
            aria-pressed={isSelected}
            onClick={() => onSelect(shop.id)}
            onKeyDown={(event) => event.key === "Enter" && onSelect(shop.id)}
            initial={{ opacity: 0, y: -40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              delay: 0.3 + index * 0.15,
              type: "spring",
              bounce: 0.5,
            }}
            className="cursor-pointer"
          >
            <path
              d={`M${x} ${y}c-22-22-22-28-22-34a22 22 0 0 1 44 0c0 6 0 12-22 34Z`}
              fill={shop.has_everything ? "#ffb91d" : "#fff"}
              stroke={isSelected ? "#d61f5c" : "#2a1033"}
              strokeWidth={isSelected ? 6 : 3}
            />
            <text
              x={x}
              y={y - 27}
              textAnchor="middle"
              fontSize="20"
              fontWeight="800"
              fill="#2a1033"
            >
              {index + 1}
            </text>
          </motion.g>
        );
      })}
      <g transform={`translate(${CENTRE - 17} ${CENTRE - 17})`}>
        <path
          d="M17 0L36 16H30V34H4V16H-2Z"
          fill="#d61f5c"
          stroke="#fff"
          strokeWidth="3"
          strokeLinejoin="round"
        />
        <rect x="13" y="20" width="9" height="14" fill="#fff" />
      </g>
    </svg>
  );
}
