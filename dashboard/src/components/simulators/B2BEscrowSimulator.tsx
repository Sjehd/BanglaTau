"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Lock, Scale, TrendingUp, Zap } from "lucide-react";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const PARTIES = [
  { role: "Customer", org: "Synthetic Buyer", vault: "Min Refund Floor (Locked)", color: "border-[#006A4E]/45 text-[#006A4E]" },
  { role: "Merchant", org: "KenaBazaar Store", vault: "Min Payout Floor (Locked)", color: "border-[#059669]/45 text-[#047857]" },
  { role: "Courier", org: "DeshCourier", vault: "SLA Penalty Clause: 300 BDT", color: "border-[#C26D2D]/45 text-[#9A521D]" },
  { role: "Escrow", org: "Shapla Pay Escrow", vault: "Authorized Final Settlement", color: "border-[#D92B3A]/45 text-[#B91C2B]" },
] as const;

export function B2BEscrowSimulator() {
  const { cinemaAutoPlay } = useObservatoryUI();
  const [day, setDay] = useState<number>(15);

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const t = window.setInterval(() => {
      setDay((d) => (d >= 30 ? 1 : d + 5));
    }, 1500);
    return () => window.clearInterval(t);
  }, [cinemaAutoPlay]);

  const driftTriggered = day >= 15;
  const needleAngle = -55 + (day / 30) * 110;

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {/* C16 4-Party Escrow Diamond + Pareto Gauge */}
      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex items-center justify-between gap-2">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-bold text-[#0F1E1A]">
            <Scale className="h-4 w-4 text-[#006A4E]" /> C16 · 4-Party B2B Escrow Diamond
          </h4>
          <span className="rounded-full border border-[#006A4E]/30 bg-[#006A4E]/10 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#006A4E]">
            Privacy Isolation: 1.0
          </span>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3">
          {PARTIES.map((p, idx) => (
            <motion.div
              key={p.role}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              whileHover={{ y: -2 }}
              transition={{ delay: idx * 0.06 }}
              className={`rounded-xl border bg-white p-3 ${p.color}`}
            >
              <div className="flex items-center justify-between">
                <span className="font-display text-xs font-bold uppercase tracking-wider">{p.role}</span>
                <motion.span
                  animate={{ scale: [1, 1.25, 1] }}
                  transition={{ duration: 2.2, repeat: Infinity, delay: idx * 0.4 }}
                  className="h-2 w-2 rounded-full bg-current"
                />
              </div>
              <div className="mt-0.5 text-xs font-semibold text-[#0F1E1A]">{p.org}</div>
              <div className="mt-2 inline-flex items-center gap-1 rounded-md bg-[#F3EFE6] px-2 py-1 font-mono text-[10px] text-[#4A5550]">
                <Lock className="h-3 w-3 shrink-0 text-[#C26D2D]" /> {p.vault}
              </div>
            </motion.div>
          ))}
        </div>

        {/* Spring Needle Pareto Gauge */}
        <div className="mt-3 flex items-center justify-between rounded-xl border border-[#E5DFD3] bg-white px-3.5 py-2">
          <span className="font-mono text-[11px] font-semibold text-[#0F1E1A]">
            Pareto Efficiency Needle (Protocol Demo)
          </span>
          <svg viewBox="0 0 80 42" className="h-9 w-18 shrink-0" aria-hidden="true">
            <path d="M 10 36 A 30 30 0 0 1 70 36" fill="none" stroke="#E5DFD3" strokeWidth="6" strokeLinecap="round" />
            <path d="M 10 36 A 30 30 0 0 1 70 36" fill="none" stroke="#006A4E" strokeWidth="6" strokeLinecap="round" strokeDasharray="94" strokeDashoffset="24" />
            <motion.line
              x1="40"
              y1="36"
              x2="40"
              y2="12"
              stroke="#D92B3A"
              strokeWidth="2.5"
              strokeLinecap="round"
              animate={{ rotate: needleAngle }}
              transition={{ type: "spring", stiffness: 180, damping: 18 }}
              style={{ transformOrigin: "40px 36px" }}
            />
            <circle cx="40" cy="36" r="3.5" fill="#0F1E1A" />
          </svg>
        </div>
      </div>

      {/* C17 30-Day Policy Drift Stream with Shockwave */}
      <div className="relative overflow-hidden rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        {driftTriggered && (
          <motion.span
            key={`drift-wave-${day === 15 ? "hit" : "post"}`}
            initial={{ scale: 0.4, opacity: 0.6 }}
            animate={{ scale: 2.2, opacity: 0 }}
            transition={{ duration: 0.9, ease: "easeOut" }}
            className="pointer-events-none absolute top-1/2 left-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[#D92B3A]"
          />
        )}

        <div className="flex items-center justify-between">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-bold text-[#0F1E1A]">
            <TrendingUp className="h-4 w-4 text-[#D92B3A]" /> C17 · 30-Day Continual Drift Stream
          </h4>
          <span className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-bold ${driftTriggered ? "bg-[#D92B3A]/15 text-[#B91C2B]" : "bg-[#C26D2D]/15 text-[#9A521D]"}`}>
            Day {day} / 30
          </span>
        </div>

        <div className="mt-4">
          <input
            type="range"
            min={1}
            max={30}
            value={day}
            onChange={(e) => setDay(Number(e.target.value))}
            aria-label="Operational Stream Day"
            className="w-full accent-[#006A4E]"
          />
          <div className="mt-1 flex justify-between font-mono text-[10px] font-medium text-[#5C6B64]">
            <span>Day 1–5 (Early)</span>
            <span className={driftTriggered ? "font-bold text-[#D92B3A]" : ""}>Day 15 (Circular Drift)</span>
            <span>Day 25–30 (Late)</span>
          </div>
        </div>

        <div className="mt-4 space-y-2 rounded-xl border border-[#E5DFD3] bg-white p-3.5 text-xs">
          <div className={`inline-flex items-center gap-1.5 font-mono font-bold ${driftTriggered ? "text-[#D92B3A]" : "text-[#006A4E]"}`}>
            {driftTriggered && <Zap className="h-3.5 w-3.5" />}
            Window: {day <= 5 ? "Early Baseline (Days 1–5)" : day < 15 ? "Pre-Drift Learning" : day === 15 ? "MID-STREAM CIRCULAR INJECTED (CIR-2026-15)" : "Post-Drift Adaptation & Retention"}
          </div>
          <p className="leading-relaxed text-[#4A5550]">
            {day < 15
              ? "Agent discovers recurring regional hub latency quirks and stores compact notes inside bounded SQLite + vectorless BM25 EpisodicMemoryStore."
              : "Updated circular takes effect mid-stream. ContinualStreamRunner measures Δ pass^k (ContinualGain) alongside PolicyRetention on pre-drift rules."}
          </p>
        </div>
      </div>
    </div>
  );
}
