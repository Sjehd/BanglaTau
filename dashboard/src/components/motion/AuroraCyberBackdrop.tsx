"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";

export function AuroraCyberBackdrop() {
  const { motionMode } = useObservatoryUI();
  const [tabActive, setTabActive] = useState<boolean>(true);

  useEffect(() => {
    const onVisibility = () => {
      setTabActive(document.visibilityState === "visible");
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  if (motionMode === "reduced") {
    return null;
  }

  const isHyper = motionMode === "hyper";
  const animateOrbs = tabActive && (isHyper || motionMode === "full");

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      {/* Volumetric Bengal Forest Green Aurora Orb */}
      <motion.div
        animate={
          animateOrbs
            ? {
                x: [0, 65, -35, 0],
                y: [0, 40, -25, 0],
                scale: [1, 1.12, 0.96, 1],
              }
            : { x: 0, y: 0, scale: 1 }
        }
        transition={{ duration: 22, repeat: Infinity, ease: "easeInOut" }}
        className="absolute -top-32 -left-24 h-[460px] w-[460px] rounded-full blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(0,106,78,0.13) 0%, rgba(5,150,105,0.05) 55%, transparent 75%)",
        }}
      />

      {/* Volumetric Shapla Crimson Aurora Orb */}
      <motion.div
        animate={
          animateOrbs
            ? {
                x: [0, -70, 30, 0],
                y: [0, 55, -30, 0],
                scale: [1, 0.94, 1.1, 1],
              }
            : { x: 0, y: 0, scale: 1 }
        }
        transition={{ duration: 26, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-16 -right-28 h-[420px] w-[420px] rounded-full blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(217,43,58,0.1) 0%, rgba(194,109,45,0.05) 55%, transparent 76%)",
        }}
      />

      {/* Volumetric Paharpur Terracotta Gold Bottom Orb */}
      <motion.div
        animate={
          animateOrbs
            ? {
                x: [0, 45, -50, 0],
                y: [0, -35, 25, 0],
              }
            : { x: 0, y: 0 }
        }
        transition={{ duration: 28, repeat: Infinity, ease: "easeInOut" }}
        className="absolute -bottom-36 left-1/3 h-[420px] w-[520px] rounded-full blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(194,109,45,0.11) 0%, rgba(0,106,78,0.04) 60%, transparent 78%)",
        }}
      />

      {/* Subtle Perspective Cyber-Grid Floor */}
      {isHyper && (
        <div
          className="absolute inset-x-0 bottom-0 h-[34vh] opacity-35"
          style={{
            backgroundImage:
              "linear-gradient(to right, rgba(0,106,78,0.09) 1px, transparent 1px), linear-gradient(to bottom, rgba(0,106,78,0.09) 1px, transparent 1px)",
            backgroundSize: "48px 48px",
            transform: "perspective(520px) rotateX(62deg)",
            transformOrigin: "50% 100%",
            maskImage: "linear-gradient(to top, rgba(0,0,0,0.6), transparent)",
            WebkitMaskImage: "linear-gradient(to top, rgba(0,0,0,0.6), transparent)",
          }}
        />
      )}

      {/* Subtle Vertical Telemetry Scanline Shimmer */}
      {isHyper && tabActive && (
        <div
          className="animate-scanline absolute inset-x-0 top-0 h-24 opacity-40"
          style={{
            background:
              "linear-gradient(to bottom, transparent 0%, rgba(0,106,78,0.055) 50%, transparent 100%)",
          }}
        />
      )}
    </div>
  );
}
