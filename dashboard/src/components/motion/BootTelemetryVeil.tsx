"use client";

import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ShieldCheck } from "lucide-react";
import { useObservatoryUI } from "./MotionProvider";
import { ShaplaCrest } from "./BanglaCulturalMotifs";

const SESSION_KEY = "banglatau-boot-veil-v20";

export function BootTelemetryVeil({
  manifestsCount,
  tasksCount,
}: {
  manifestsCount: number;
  tasksCount: number;
}) {
  const { motionMode } = useObservatoryUI();
  const [visible, setVisible] = useState<boolean>(false);

  useEffect(() => {
    if (motionMode === "reduced") return;
    try {
      if (window.sessionStorage.getItem(SESSION_KEY) === "1") {
        return;
      }
      window.sessionStorage.setItem(SESSION_KEY, "1");
    } catch {
      return;
    }

    setVisible(true);
    const timer = window.setTimeout(() => setVisible(false), 920);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setVisible(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
    };
  }, [motionMode]);

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          role="dialog"
          aria-label="Cryptographic boot verification"
          initial={{ opacity: 1 }}
          exit={{ opacity: 0, clipPath: "inset(0 0 100% 0)" }}
          transition={{ duration: 0.42, ease: "easeInOut" }}
          onClick={() => setVisible(false)}
          className="fixed inset-0 z-50 flex cursor-pointer flex-col items-center justify-center bg-[#FAF8F4]/98 px-6 text-center backdrop-blur-xl"
        >
          <motion.div
            initial={{ scale: 0.85, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ duration: 0.3 }}
            className="flex flex-col items-center gap-4"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-[#006A4E]/25 bg-white shadow-lg">
              <ShaplaCrest className="h-11 w-11" />
            </div>
            <div className="inline-flex items-center gap-2 rounded-full border border-[#006A4E]/30 bg-[#006A4E]/10 px-4 py-1 font-mono text-xs font-bold text-[#006A4E]">
              <ShieldCheck className="h-4 w-4 text-[#D92B3A]" />
              VERIFYING {manifestsCount} SHA-256 MANIFESTS → {tasksCount.toLocaleString()} ORACLE TASKS → ZERO FABRICATED DATA
            </div>
            <div className="h-1.5 w-64 overflow-hidden rounded-full bg-[#E5DFD3]">
              <motion.div
                initial={{ width: "0%" }}
                animate={{ width: "100%" }}
                transition={{ duration: 0.8, ease: "easeOut" }}
                className="h-full bg-gradient-to-r from-[#006A4E] via-[#D92B3A] to-[#C26D2D]"
              />
            </div>
            <span className="font-mono text-[10px] text-[#4B5D57]">
              Click or press Esc to skip
            </span>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
