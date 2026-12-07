"use client";

import React, { useEffect, useState } from "react";
import { motion, useMotionValue, useSpring } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";
import { isHighMotion } from "@/lib/motion-engine";

export function CursorAuraAndReticle() {
  const { motionMode } = useObservatoryUI();
  const [enabled, setEnabled] = useState<boolean>(false);
  const [hoverInteractive, setHoverInteractive] = useState<boolean>(false);
  const [visible, setVisible] = useState<boolean>(false);

  const rawX = useMotionValue(-400);
  const rawY = useMotionValue(-400);

  const auraX = useSpring(rawX, { stiffness: 120, damping: 24, mass: 0.7 });
  const auraY = useSpring(rawY, { stiffness: 120, damping: 24, mass: 0.7 });

  const reticleX = useSpring(rawX, { stiffness: 460, damping: 32, mass: 0.4 });
  const reticleY = useSpring(rawY, { stiffness: 460, damping: 32, mass: 0.4 });

  useEffect(() => {
    const finePointer = window.matchMedia("(pointer: fine)");
    setEnabled(finePointer.matches);
    const onMediaChange = (e: MediaQueryListEvent) => setEnabled(e.matches);
    finePointer.addEventListener("change", onMediaChange);
    return () => finePointer.removeEventListener("change", onMediaChange);
  }, []);

  useEffect(() => {
    if (!enabled || !isHighMotion(motionMode)) return;

    const onMove = (e: MouseEvent) => {
      rawX.set(e.clientX);
      rawY.set(e.clientY);
      setVisible(true);
      const target = e.target;
      if (target instanceof HTMLElement) {
        const interactive = target.closest("button, a, input, [role='button']");
        setHoverInteractive(Boolean(interactive));
      } else {
        setHoverInteractive(false);
      }
    };

    const onLeave = () => {
      setVisible(false);
      setHoverInteractive(false);
    };

    window.addEventListener("mousemove", onMove, { passive: true });
    document.addEventListener("mouseleave", onLeave);
    return () => {
      window.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseleave", onLeave);
    };
  }, [enabled, motionMode, rawX, rawY]);

  if (!enabled || !isHighMotion(motionMode)) {
    return null;
  }

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-30 overflow-hidden">
      {/* 600px soft emerald/crimson/terracotta plasma spotlight */}
      <motion.div
        style={{
          x: auraX,
          y: auraY,
          translateX: "-50%",
          translateY: "-50%",
        }}
        animate={{ opacity: visible ? (motionMode === "hyper" ? 0.65 : 0.4) : 0 }}
        transition={{ duration: 0.25 }}
        className="h-[580px] w-[580px] rounded-full"
      >
        <div
          className="h-full w-full rounded-full"
          style={{
            background:
              "radial-gradient(circle, rgba(0,106,78,0.12) 0%, rgba(194,109,45,0.06) 36%, rgba(217,43,58,0.03) 58%, transparent 72%)",
          }}
        />
      </motion.div>

      {/* Magnetic crosshair reticle ring */}
      {motionMode === "hyper" && (
        <motion.div
          style={{
            x: reticleX,
            y: reticleY,
            translateX: "-50%",
            translateY: "-50%",
          }}
          animate={{
            opacity: visible ? 0.85 : 0,
            scale: hoverInteractive ? 1.55 : 1,
            borderColor: hoverInteractive ? "rgba(217,43,58,0.65)" : "rgba(0,106,78,0.45)",
          }}
          transition={{ type: "spring", stiffness: 360, damping: 24 }}
          className="fixed top-0 left-0 h-7 w-7 rounded-full border"
        >
          <span className="absolute top-1/2 left-1/2 h-1 w-1 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#006A4E]" />
        </motion.div>
      )}
    </div>
  );
}
