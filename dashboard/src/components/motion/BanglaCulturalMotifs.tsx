"use client";

import React from "react";
import { motion } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";

/**
 * Shapla (শাপলা — National Water Lily of Bangladesh) geometric emblem
 */
export function ShaplaCrest({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" fill="none" className={className} aria-hidden="true">
      {/* Rising crimson sun behind petals */}
      <circle cx="32" cy="22" r="10" fill="#D92B3A" opacity="0.9" />
      {/* Center lotus petal */}
      <path
        d="M32 10 C37 21 38 33 32 45 C26 33 27 21 32 10 Z"
        fill="#FFFFFF"
        stroke="#006A4E"
        strokeWidth="2.2"
      />
      {/* Inner side petals */}
      <path
        d="M32 45 C21 37 16 26 19 16 C26 22 30 32 32 45 Z"
        fill="#FAF8F4"
        stroke="#006A4E"
        strokeWidth="2"
      />
      <path
        d="M32 45 C43 37 48 26 45 16 C38 22 34 32 32 45 Z"
        fill="#FAF8F4"
        stroke="#006A4E"
        strokeWidth="2"
      />
      {/* Outer wide petals */}
      <path
        d="M32 45 C17 44 9 36 10 27 C19 30 26 37 32 45 Z"
        fill="#E6F4EF"
        stroke="#006A4E"
        strokeWidth="1.8"
      />
      <path
        d="M32 45 C47 44 55 36 54 27 C45 30 38 37 32 45 Z"
        fill="#E6F4EF"
        stroke="#006A4E"
        strokeWidth="1.8"
      />
      {/* Padma river ripples */}
      <path
        d="M14 51 Q23 47 32 51 Q41 55 50 51"
        stroke="#006A4E"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M20 56 Q32 52 44 56"
        stroke="#C26D2D"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

/**
 * Alpona (আলপনা) — Traditional Bengali ceremonial lotus mandala watermark
 */
export function AlponaMandala({ className = "" }: { className?: string }) {
  const { motionMode } = useObservatoryUI();
  const petals = Array.from({ length: 12 }, (_, i) => i * 30);

  return (
    <motion.svg
      viewBox="0 0 400 400"
      fill="none"
      aria-hidden="true"
      animate={motionMode === "reduced" ? { rotate: 0 } : { rotate: 360 }}
      transition={
        motionMode === "reduced"
          ? { duration: 0 }
          : { duration: 90, repeat: Infinity, ease: "linear" }
      }
      className={className}
    >
      <circle cx="200" cy="200" r="182" stroke="#006A4E" strokeWidth="1.2" strokeDasharray="6 6" opacity="0.24" />
      <circle cx="200" cy="200" r="144" stroke="#C26D2D" strokeWidth="1.2" opacity="0.22" />
      <circle cx="200" cy="200" r="96" stroke="#D92B3A" strokeWidth="1.2" strokeDasharray="4 4" opacity="0.22" />
      <circle cx="200" cy="200" r="36" fill="#D92B3A" opacity="0.08" />

      {petals.map((deg) => (
        <g key={deg} transform={`rotate(${deg} 200 200)`}>
          <path
            d="M200 28 C214 68 214 108 200 144 C186 108 186 68 200 28 Z"
            stroke="#006A4E"
            strokeWidth="1.2"
            fill="rgba(0,106,78,0.03)"
            opacity="0.35"
          />
          <path
            d="M200 96 C209 124 209 148 200 168 C191 148 191 124 200 96 Z"
            stroke="#C26D2D"
            strokeWidth="1.1"
            opacity="0.35"
          />
          <circle cx="200" cy="18" r="3" fill="#D92B3A" opacity="0.32" />
        </g>
      ))}
    </motion.svg>
  );
}

/**
 * Jamdani (জামদানি) geometric diamond weave section divider
 */
export function JamdaniDivider({ label }: { label?: string }) {
  return (
    <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-2 sm:px-6 lg:px-8" aria-hidden={!label}>
      <div className="h-[1px] flex-1 bg-gradient-to-r from-transparent via-[#006A4E]/30 to-[#C26D2D]/40" />
      <div className="flex items-center gap-2">
        <svg viewBox="0 0 120 18" className="h-4 w-24 shrink-0" fill="none" aria-hidden="true">
          {[12, 36, 60, 84, 108].map((cx, i) => (
            <g key={cx}>
              <polygon
                points={`${cx},2 ${cx + 7},9 ${cx},16 ${cx - 7},9`}
                fill={i === 2 ? "#D92B3A" : "none"}
                fillOpacity={i === 2 ? 0.85 : 0}
                stroke={i % 2 === 0 ? "#006A4E" : "#C26D2D"}
                strokeWidth="1.4"
              />
              <circle cx={cx} cy={9} r="1.6" fill={i === 2 ? "#FAF8F4" : "#006A4E"} />
            </g>
          ))}
        </svg>
        {label && (
          <span className="font-bn text-xs font-medium tracking-wide text-[#006A4E]">
            {label}
          </span>
        )}
      </div>
      <div className="h-[1px] flex-1 bg-gradient-to-l from-transparent via-[#006A4E]/30 to-[#C26D2D]/40" />
    </div>
  );
}
