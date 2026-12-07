"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";
import type { ScrambleCharset } from "@/types/motion";
import { mulberry32 } from "@/lib/motion-engine";

const CHARSETS: Readonly<Record<ScrambleCharset, string>> = {
  hex: "0123456789ABCDEF",
  bangla: "অআইঈউঊকখগঘচছজঝটঠডঢতথদধনপফবভমযরলশষসহ০১২৩৪৫৬৭৮৯",
  latin: "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
  mixed: "অআকখগঘতদধনপবমরলশস০১২৩৪৫৬৭৮৯0123456789ABCDEF",
};

export function ScrambleText({
  text,
  charset = "mixed",
  className = "",
  scrambleOnHover = true,
}: {
  text: string;
  charset?: ScrambleCharset;
  className?: string;
  scrambleOnHover?: boolean;
}) {
  const { motionMode } = useObservatoryUI();
  const [rendered, setRendered] = useState<string>(text);
  const rafRef = useRef<number>(0);

  const runScramble = useCallback(() => {
    if (motionMode === "reduced") {
      setRendered(text);
      return;
    }
    cancelAnimationFrame(rafRef.current);
    const glyphs = CHARSETS[charset];
    const chars = Array.from(text);
    const duration = 420;
    const start = performance.now();
    let seed = text.length * 1337 + 19;

    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const lockedCount = Math.floor(progress * chars.length);
      seed += 1;
      const rng = mulberry32(seed);
      const next = chars
        .map((ch, idx) => {
          if (idx < lockedCount || ch === " " || ch === "·" || ch === "-") {
            return ch;
          }
          const gIdx = Math.floor(rng() * glyphs.length);
          return glyphs[gIdx] ?? ch;
        })
        .join("");
      setRendered(next);
      if (progress < 1) {
        rafRef.current = requestAnimationFrame(step);
      } else {
        setRendered(text);
      }
    };

    rafRef.current = requestAnimationFrame(step);
  }, [charset, motionMode, text]);

  useEffect(() => {
    runScramble();
    return () => cancelAnimationFrame(rafRef.current);
  }, [runScramble]);

  return (
    <span
      onMouseEnter={scrambleOnHover ? runScramble : undefined}
      className={className}
    >
      {rendered}
    </span>
  );
}

export function SplitRevealHeading({
  primary,
  secondary,
  className = "",
}: {
  primary: string;
  secondary: string;
  className?: string;
}) {
  const { motionMode } = useObservatoryUI();
  const secondaryWords = secondary.split(" ");

  return (
    <h1 className={`font-display text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl ${className}`}>
      <motion.span
        initial={motionMode === "reduced" ? { opacity: 1 } : { opacity: 0, rotateX: -35, y: 14 }}
        animate={{ opacity: 1, rotateX: 0, y: 0 }}
        transition={{ duration: 0.55, ease: "easeOut" }}
        style={{ transformPerspective: 800, display: "inline-block" }}
        className="shimmer-text"
      >
        {primary}
      </motion.span>
      <span className="mt-1 flex flex-wrap gap-x-3 text-[#0F1E1A]">
        {secondaryWords.map((word, idx) => (
          <motion.span
            key={`${word}-${idx}`}
            initial={motionMode === "reduced" ? { opacity: 1 } : { opacity: 0, rotateX: -40, y: 16 }}
            animate={{ opacity: 1, rotateX: 0, y: 0 }}
            transition={{ duration: 0.48, delay: 0.08 + idx * 0.07, ease: "easeOut" }}
            style={{ transformPerspective: 800, display: "inline-block" }}
          >
            {word}
          </motion.span>
        ))}
      </span>
    </h1>
  );
}
