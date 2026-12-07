"use client";

import React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";
import { mulberry32 } from "@/lib/motion-engine";

const SPARK_COLORS: readonly string[] = ["#006A4E", "#059669", "#D92B3A", "#C26D2D"];

export function SparkBurstOverlay() {
  const { sparkQueue, motionMode } = useObservatoryUI();

  if (motionMode === "reduced" || sparkQueue.length === 0) {
    return null;
  }

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-50 overflow-hidden">
      <AnimatePresence>
        {sparkQueue.map((burst) => {
          const rng = mulberry32(burst.id * 9973);
          const particles = Array.from({ length: 18 }, (_, i) => {
            const angle = (i / 18) * Math.PI * 2 + (rng() - 0.5) * 0.28;
            const dist = 34 + rng() * 56;
            const color = SPARK_COLORS[i % SPARK_COLORS.length] ?? "#006A4E";
            const size = 3 + rng() * 3.5;
            return {
              key: `${burst.id}-${i}`,
              dx: Math.cos(angle) * dist,
              dy: Math.sin(angle) * dist,
              color,
              size,
            };
          });

          return (
            <div
              key={burst.id}
              style={{ left: burst.x, top: burst.y }}
              className="fixed h-0 w-0"
            >
              {/* Expanding shockwave ring */}
              <motion.span
                initial={{ scale: 0.2, opacity: 0.8 }}
                animate={{ scale: 2.8, opacity: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.55, ease: "easeOut" }}
                className="absolute -top-4 -left-4 h-8 w-8 rounded-full border-2 border-[#006A4E]"
              />
              {particles.map((p) => (
                <motion.span
                  key={p.key}
                  initial={{ x: 0, y: 0, scale: 1, opacity: 1 }}
                  animate={{ x: p.dx, y: p.dy, scale: 0, opacity: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.65, ease: "easeOut" }}
                  style={{
                    width: p.size,
                    height: p.size,
                    backgroundColor: p.color,
                  }}
                  className="absolute rounded-full"
                />
              ))}
            </div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
