"use client";

import React from "react";
import { useObservatoryUI } from "./MotionProvider";

export function BorderBeam({
  variant = "emerald",
  className = "",
}: {
  variant?: "emerald" | "crimson" | "terracotta";
  className?: string;
}) {
  const { motionMode } = useObservatoryUI();
  if (motionMode === "reduced") return null;

  const gradient =
    variant === "crimson"
      ? "conic-gradient(from 0deg, transparent 0deg, transparent 275deg, #D92B3A 315deg, #C26D2D 345deg, transparent 360deg)"
      : variant === "terracotta"
        ? "conic-gradient(from 0deg, transparent 0deg, transparent 275deg, #C26D2D 315deg, #006A4E 345deg, transparent 360deg)"
        : "conic-gradient(from 0deg, transparent 0deg, transparent 270deg, #006A4E 310deg, #059669 335deg, #D92B3A 352deg, transparent 360deg)";

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] ${className}`}
      style={{
        padding: "1.5px",
        WebkitMask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
        WebkitMaskComposite: "xor",
        maskComposite: "exclude",
      }}
    >
      <div
        className="animate-border-beam absolute top-1/2 left-1/2 h-[220%] w-[220%]"
        style={{ background: gradient }}
      />
    </div>
  );
}
