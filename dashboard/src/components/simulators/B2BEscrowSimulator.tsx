"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import { Lock, Scale, TrendingUp } from "lucide-react";

const PARTIES = [
  { role: "Customer", org: "Synthetic Buyer", vault: "Min Refund Floor (Locked)", color: "border-emerald-400/50 text-emerald-300" },
  { role: "Merchant", org: "KenaBazaar Store", vault: "Min Payout Floor (Locked)", color: "border-cyan-400/50 text-cyan-300" },
  { role: "Courier", org: "DeshCourier", vault: "SLA Penalty Clause: 300 BDT", color: "border-amber-400/50 text-amber-300" },
  { role: "Escrow", org: "Shapla Pay Escrow", vault: "Authorized Final Settlement", color: "border-violet-400/50 text-violet-300" },
] as const;

export function B2BEscrowSimulator() {
  const [day, setDay] = useState<number>(15);

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {/* C16 4-Party Escrow Diamond */}
      <div className="rounded-2xl border border-slate-800/80 bg-[#070B14] p-5">
        <div className="flex items-center justify-between">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-semibold text-slate-100">
            <Scale className="h-4 w-4 text-emerald-400" /> C16 · 4-Party B2B Escrow Diamond
          </h4>
          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300">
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
              className={`rounded-xl border bg-slate-900/70 p-3 ${p.color}`}
            >
              <div className="font-display text-xs font-bold uppercase tracking-wider">{p.role}</div>
              <div className="mt-0.5 text-xs text-slate-200">{p.org}</div>
              <div className="mt-2 inline-flex items-center gap-1 rounded-md bg-slate-950/80 px-2 py-1 font-mono text-[10px] text-slate-400">
                <Lock className="h-3 w-3 text-amber-400" /> {p.vault}
              </div>
            </motion.div>
          ))}
        </div>

        <p className="mt-3 text-xs text-slate-400">
          Scored by <code className="font-mono text-cyan-300">score_b2b_episode</code> on Contract Compliance,
          Pareto Surplus Efficiency, Zero Private Bound Leakage, and Final Escrow DB Hash.
        </p>
      </div>

      {/* C17 30-Day Policy Drift Stream */}
      <div className="rounded-2xl border border-slate-800/80 bg-[#070B14] p-5">
        <div className="flex items-center justify-between">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-semibold text-slate-100">
            <TrendingUp className="h-4 w-4 text-cyan-400" /> C17 · 30-Day Continual Drift Stream
          </h4>
          <span className="font-mono text-xs text-amber-300">Day {day} / 30</span>
        </div>

        <div className="mt-4">
          <input
            type="range"
            min={1}
            max={30}
            value={day}
            onChange={(e) => setDay(Number(e.target.value))}
            aria-label="Operational Stream Day"
            className="w-full accent-emerald-400"
          />
          <div className="mt-1 flex justify-between font-mono text-[10px] text-slate-500">
            <span>Day 1–5 (Early)</span>
            <span>Day 15 (Circular Drift)</span>
            <span>Day 25–30 (Late)</span>
          </div>
        </div>

        <div className="mt-4 space-y-2 rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
          <div className="font-mono text-emerald-300">
            Window: {day <= 5 ? "Early Baseline (Days 1–5)" : day < 15 ? "Pre-Drift Learning" : day === 15 ? "MID-STREAM CIRCULAR INJECTED (CIR-2026-15)" : "Post-Drift Adaptation & Retention"}
          </div>
          <p className="text-slate-300">
            {day < 15
              ? "Agent discovers recurring regional hub latency quirks and stores compact notes inside bounded SQLite + vectorless BM25 EpisodicMemoryStore."
              : "Updated circular takes effect mid-stream. ContinualStreamRunner measures Δ pass^k (ContinualGain) alongside PolicyRetention on pre-drift rules."}
          </p>
        </div>
      </div>
    </div>
  );
}
