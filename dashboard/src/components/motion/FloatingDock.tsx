"use client";

import React, { useRef } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import {
  Compass,
  GitBranch,
  Grid2x2,
  Cpu,
  Radar,
  Lock,
  Film,
  type LucideIcon,
} from "lucide-react";
import { useObservatoryUI } from "./MotionProvider";

interface DockNavItem {
  readonly id: string;
  readonly label: string;
  readonly href: string;
  readonly icon: LucideIcon;
}

const DOCK_ITEMS: readonly DockNavItem[] = [
  { id: "hero", label: "Hero", href: "#top", icon: Compass },
  { id: "evolution", label: "Evolution", href: "#evolution", icon: GitBranch },
  { id: "matrix", label: "Conditions", href: "#conditions", icon: Grid2x2 },
  { id: "playground", label: "Simulators", href: "#playground", icon: Cpu },
  { id: "leaderboard", label: "Leaderboard", href: "#leaderboard", icon: Radar },
  { id: "vault", label: "Vault", href: "#vault", icon: Lock },
];

function DockIconButton({
  item,
  mouseX,
}: {
  item: DockNavItem;
  mouseX: ReturnType<typeof useMotionValue<number>>;
}) {
  const ref = useRef<HTMLAnchorElement | null>(null);
  const { motionMode } = useObservatoryUI();
  const distance = useTransform(mouseX, (val) => {
    const rect = ref.current?.getBoundingClientRect();
    if (!rect) return 140;
    return val - (rect.left + rect.width / 2);
  });

  const widthRaw = useTransform(distance, [-110, 0, 110], [38, 52, 38]);
  const width = useSpring(widthRaw, { stiffness: 320, damping: 22 });
  const Icon = item.icon;

  return (
    <motion.a
      ref={ref}
      href={item.href}
      {...(motionMode === "reduced" ? {} : { style: { width, height: width } })}
      className="group relative flex h-10 w-10 items-center justify-center rounded-2xl border border-[#E5DFD3] bg-white text-[#0F1E1A] shadow-xs transition-colors hover:border-[#006A4E] hover:bg-[#006A4E] hover:text-white"
      aria-label={item.label}
      title={item.label}
    >
      <Icon className="h-4 w-4" />
      <span className="pointer-events-none absolute -top-8 rounded-md bg-[#0F1E1A] px-2 py-0.5 font-mono text-[10px] font-semibold text-white opacity-0 transition group-hover:opacity-100">
        {item.label}
      </span>
    </motion.a>
  );
}

export function FloatingDock() {
  const { cinemaAutoPlay, toggleCinemaAutoPlay, showToast, emitSpark } = useObservatoryUI();
  const mouseX = useMotionValue<number>(Infinity);

  return (
    <nav
      aria-label="Observatory quick navigation dock"
      onMouseMove={(e) => mouseX.set(e.clientX)}
      onMouseLeave={() => mouseX.set(Infinity)}
      className="fixed bottom-4 left-1/2 z-40 hidden -translate-x-1/2 items-end gap-2 rounded-3xl border border-[#006A4E]/20 bg-[#FAF8F4]/92 px-3 py-2 shadow-[0_14px_38px_-10px_rgba(15,30,26,0.22)] backdrop-blur-xl md:flex"
    >
      {DOCK_ITEMS.map((item) => (
        <DockIconButton key={item.id} item={item} mouseX={mouseX} />
      ))}

      <div className="mx-1 h-7 w-px bg-[#E5DFD3]" />

      <button
        type="button"
        onClick={(e) => {
          toggleCinemaAutoPlay();
          emitSpark(e.clientX, e.clientY);
          showToast(cinemaAutoPlay ? "Cinema Auto-Demo Paused" : "Cinema Auto-Demo Activated");
          if (!cinemaAutoPlay) {
            document.getElementById("playground")?.scrollIntoView({ behavior: "smooth" });
          }
        }}
        className={`inline-flex h-10 items-center gap-1.5 rounded-2xl px-3 font-mono text-[11px] font-bold transition ${
          cinemaAutoPlay
            ? "bg-[#D92B3A] text-white shadow-sm"
            : "border border-[#006A4E]/30 bg-[#006A4E]/10 text-[#006A4E] hover:bg-[#006A4E] hover:text-white"
        }`}
      >
        <Film className="h-3.5 w-3.5" />
        <span>{cinemaAutoPlay ? "Cinema ON" : "Cinema"}</span>
      </button>
    </nav>
  );
}
