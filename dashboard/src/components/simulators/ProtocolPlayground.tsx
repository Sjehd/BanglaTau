"use client";

import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Film, Pause } from "lucide-react";
import { A2AMeshSimulator } from "./A2AMeshSimulator";
import { CausalInvariantSimulator } from "./CausalInvariantSimulator";
import { SouthAsiaScriptSimulator } from "./SouthAsiaScriptSimulator";
import { MerkleAndPiiSimulator } from "./MerkleAndPiiSimulator";
import { B2BEscrowSimulator } from "./B2BEscrowSimulator";
import { useObservatoryUI } from "@/components/motion/MotionProvider";
import { BorderBeam } from "@/components/motion/BorderBeam";

const TABS = [
  { id: "a2a", label: "C19 · A2A Zero-Trust" },
  { id: "causal", label: "C20 · Causal Invariants" },
  { id: "southasia", label: "C21 · 10-Locale MSPI" },
  { id: "merkle", label: "C15/C22/C23 · Merkle & PII" },
  { id: "b2b", label: "C16/C17 · B2B & Drift" },
] as const;

type TabId = (typeof TABS)[number]["id"];

const CYCLE_MS = 6500;

export function ProtocolPlayground() {
  const { cinemaAutoPlay, toggleCinemaAutoPlay, emitSpark } = useObservatoryUI();
  const [active, setActive] = useState<TabId>("a2a");
  const [cycleKey, setCycleKey] = useState<number>(0);

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const timer = window.setInterval(() => {
      setActive((prev) => {
        const idx = TABS.findIndex((t) => t.id === prev);
        const nextTab = TABS[(idx + 1) % TABS.length];
        return nextTab ? nextTab.id : "a2a";
      });
      setCycleKey((k) => k + 1);
    }, CYCLE_MS);
    return () => window.clearInterval(timer);
  }, [cinemaAutoPlay]);

  return (
    <section id="playground" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="font-mono text-xs font-semibold uppercase tracking-widest text-[#006A4E]">
            Interactive Deterministic Architecture · প্রোটোকল পরীক্ষাগার
          </span>
          <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-[#0F1E1A] sm:text-4xl">
            Live Protocol Simulators
          </h2>
          <p className="mt-2 max-w-2xl text-sm text-[#4A5550]">
            Explore BanglaTau&apos;s v11.0–v20.0 evaluation mechanics interactively. All simulations are
            deterministic protocol demonstrations — zero fabricated model scores.
          </p>
        </div>

        {/* Cinema Auto-Play button with animated countdown progress ring */}
        <button
          type="button"
          onClick={(e) => {
            toggleCinemaAutoPlay();
            emitSpark(e.clientX, e.clientY);
          }}
          className={`inline-flex items-center gap-2.5 self-start rounded-full px-4 py-2 font-mono text-xs font-bold transition sm:self-auto ${
            cinemaAutoPlay
              ? "bg-[#D92B3A] text-white shadow-md"
              : "border border-[#006A4E]/35 bg-white text-[#006A4E] shadow-xs hover:bg-[#006A4E] hover:text-white"
          }`}
        >
          <span className="relative flex h-5 w-5 items-center justify-center">
            {cinemaAutoPlay && (
              <svg viewBox="0 0 24 24" className="absolute inset-0 h-5 w-5 -rotate-90">
                <motion.circle
                  key={cycleKey}
                  cx="12"
                  cy="12"
                  r="10"
                  fill="none"
                  stroke="rgba(255,255,255,0.85)"
                  strokeWidth="2"
                  strokeDasharray="62.8"
                  initial={{ strokeDashoffset: 62.8 }}
                  animate={{ strokeDashoffset: 0 }}
                  transition={{ duration: CYCLE_MS / 1000, ease: "linear" }}
                />
              </svg>
            )}
            {cinemaAutoPlay ? <Pause className="h-3 w-3" /> : <Film className="h-3.5 w-3.5" />}
          </span>
          <span>{cinemaAutoPlay ? "Cinema Auto-Play: ON" : "Cinema Auto-Play"}</span>
        </button>
      </div>

      <div className="mb-6 flex flex-wrap gap-2">
        {TABS.map((tab) => {
          const isCurrent = tab.id === active;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActive(tab.id)}
              className={`relative rounded-full px-4 py-2 font-mono text-xs font-semibold transition ${
                isCurrent
                  ? "text-white"
                  : "border border-[#E5DFD3] bg-white text-[#4A5550] hover:border-[#006A4E]/40 hover:text-[#0F1E1A]"
              }`}
            >
              {isCurrent && (
                <motion.span
                  layoutId="playground-tab-pill"
                  transition={{ type: "spring", stiffness: 360, damping: 30 }}
                  className="absolute inset-0 rounded-full bg-[#006A4E] shadow-sm"
                />
              )}
              <span className="relative z-10">{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="nakshi-card relative overflow-hidden rounded-3xl p-5 sm:p-7">
        <BorderBeam variant={cinemaAutoPlay ? "crimson" : "emerald"} />
        <AnimatePresence mode="wait">
          <motion.div
            key={active}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.22 }}
          >
            {active === "a2a" && <A2AMeshSimulator />}
            {active === "causal" && <CausalInvariantSimulator />}
            {active === "southasia" && <SouthAsiaScriptSimulator />}
            {active === "merkle" && <MerkleAndPiiSimulator />}
            {active === "b2b" && <B2BEscrowSimulator />}
          </motion.div>
        </AnimatePresence>
      </div>
    </section>
  );
}
