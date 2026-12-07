"use client";

import React, { useRef, useState } from "react";
import { motion, useMotionValue, useSpring } from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";
import { isHighMotion } from "@/lib/motion-engine";

export function HoloTiltCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const { motionMode } = useObservatoryUI();
  const ref = useRef<HTMLDivElement | null>(null);
  const rx = useMotionValue(0);
  const ry = useMotionValue(0);
  const srx = useSpring(rx, { stiffness: 220, damping: 24 });
  const sry = useSpring(ry, { stiffness: 220, damping: 24 });

  const [glare, setGlare] = useState<{ x: number; y: number; active: boolean }>({
    x: 50,
    y: 50,
    active: false,
  });

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!isHighMotion(motionMode) || !ref.current) return;
    if (window.innerWidth < 768) return;
    const rect = ref.current.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const relY = (e.clientY - rect.top) / rect.height;
    const tiltStrength = motionMode === "hyper" ? 10 : 7;
    rx.set(-(relY - 0.5) * tiltStrength);
    ry.set((relX - 0.5) * tiltStrength);
    setGlare({ x: relX * 100, y: relY * 100, active: true });
  };

  const handleLeave = () => {
    rx.set(0);
    ry.set(0);
    setGlare((prev) => ({ ...prev, active: false }));
  };

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={{
        rotateX: isHighMotion(motionMode) ? srx : 0,
        rotateY: isHighMotion(motionMode) ? sry : 0,
        transformPerspective: 950,
        transformStyle: "preserve-3d",
      }}
      className={`relative ${className}`}
    >
      {/* Holographic iridescent specular glare */}
      {isHighMotion(motionMode) && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-10 rounded-[inherit] transition-opacity duration-300"
          style={{
            opacity: glare.active ? 0.55 : 0,
            background: `radial-gradient(280px circle at ${glare.x.toFixed(1)}% ${glare.y.toFixed(1)}%, rgba(255,255,255,0.65), rgba(0,106,78,0.08) 38%, rgba(217,43,58,0.05) 62%, transparent 78%)`,
          }}
        />
      )}
      <div className="relative z-20">{children}</div>
    </motion.div>
  );
}
