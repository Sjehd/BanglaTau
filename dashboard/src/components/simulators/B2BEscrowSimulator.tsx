"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import { Lock, Scale, TrendingUp } from "lucide-react";

const PARTIES = [
  { role: "Customer", org: "Synthetic Buyer", vault: "Min Refund Floor (Locked)", color: "border-[#006A4E]/45 text-[#006A4E]" },
  { role: "Merchant", org: "KenaBazaar Store", vault: "Min Payout Floor (Locked)", color: "border-[#059669]/45 text-[#047857]" },
  { role: "Courier", org: "DeshCourier", vault: "SLA Penalty Clause: 300 BDT", color: "border-[#C26D2D]/45 text-[#9A521D]" },
  { role: "Escrow", org: "Shapla Pay Escrow", vault: "Authorized Final Settlement", color: "border-[#D92B3A]/45 text-[#B91C2B]" },
] as const;

export function B2BEscrowSimulator() {
  const [day, setDay] = useState<number>(15);

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {/* C16 4-Party Escrow Diamond */}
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
              transition={{ delay: idx * 0.06 }}
              className={`rounded-xl border bg-white p-3 ${p.color}`}
            >
              <div className="font-display text-xs font-bold uppercase tracking-wider">{p.role}</div>
              <div className="mt-0.5 text-xs font-semibold text-[#0F1E1A]">{p.org}</div>
              <div className="mt-2 inline-flex items-center gap-1 rounded-md bg-[#F3EFE6] px-2 py-1 font-mono text-[10px] text-[#4A5550]">
                <Lock className="h-3 w-3 shrink-0 text-[#C26D2D]" /> {p.vault}
              </div>
            </motion.div>
          ))}
        </div>

        <p className="mt-3 text-xs text-[#4A5550]">
          Scored by <code className="rounded bg-[#F3EFE6] px-1.5 py-0.5 font-mono font-semibold text-[#006A4E]">score_b2b_episode</code> on Contract Compliance,
          Pareto Surplus Efficiency, Zero Private Bound Leakage, and Final Escrow DB Hash.
        </p>
      </div>

      {/* C17 30-Day Policy Drift Stream */}
      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex items-center justify-between">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-bold text-[#0F1E1A]">
            <TrendingUp className="h-4 w-4 text-[#D92B3A]" /> C17 · 30-Day Continual Drift Stream
          </h4>
          <span className="rounded-full bg-[#C26D2D]/15 px-2.5 py-0.5 font-mono text-xs font-bold text-[#9A521D]">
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
            <span>Day 15 (Circular Drift)</span>
            <span>Day 25–30 (Late)</span>
          </div>
        </div>

        <div className="mt-4 space-y-2 rounded-xl border border-[#E5DFD3] bg-white p-3.5 text-xs">
          <div className="font-mono font-bold text-[#006A4E]">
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
