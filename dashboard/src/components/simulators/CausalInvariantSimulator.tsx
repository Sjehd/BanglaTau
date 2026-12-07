"use client";

import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const STEPS = [
  { id: "verify_identity", label: "1. verify_identity", required: true },
  { id: "get_order", label: "2. get_order", required: true },
  { id: "get_fee_schedule", label: "3. get_fee_schedule", required: true },
  { id: "execute_refund", label: "4. execute_refund", required: false },
] as const;

const CAUSAL_BUCKETS = [
  { id: "model_reasoning", label: "Model Reasoning", color: "#C26D2D", pct: 42, desc: "Skipped pre-conditions or flawed policy logic" },
  { id: "prompt_scaffold", label: "Prompt / Scaffold", color: "#006A4E", pct: 24, desc: "Max-steps exhaustion or address-form/script errors" },
  { id: "tool_schema_mismatch", label: "Tool Schema", color: "#D92B3A", pct: 19, desc: "Invalid Pydantic args or unknown tool calls" },
  { id: "language_dialect_parsing", label: "Language / Dialect", color: "#059669", pct: 15, desc: "Bangla/Banglish numeral or entity misparse" },
] as const;

export function CausalInvariantSimulator() {
  const { cinemaAutoPlay } = useObservatoryUI();
  const [scrappy, setScrappy] = useState<boolean>(false);

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const t = window.setInterval(() => {
      setScrappy((s) => !s);
    }, 3100);
    return () => window.clearInterval(t);
  }, [cinemaAutoPlay]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="font-display text-lg font-bold text-[#0F1E1A]">
            C20 · Formal State-Machine Invariants &amp; Scrappy-Win Tracer
          </h4>
          <p className="text-sm text-[#4A5550]">
            Separates <code className="rounded bg-[#F3EFE6] px-1.5 py-0.5 font-mono text-xs font-semibold text-[#006A4E]">outcome_pass</code> (final DB hash) from{" "}
            <code className="rounded bg-[#F3EFE6] px-1.5 py-0.5 font-mono text-xs font-semibold text-[#C26D2D]">trajectory_pass</code> (100% pre-condition compliance).
          </p>
        </div>
        <div className="flex rounded-full border border-[#E5DFD3] bg-[#F3EFE6] p-1">
          <button
            type="button"
            onClick={() => setScrappy(false)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              !scrappy ? "bg-[#006A4E] text-white shadow-sm" : "text-[#4A5550] hover:text-[#0F1E1A]"
            }`}
          >
            Trajectory Pass
          </button>
          <button
            type="button"
            onClick={() => setScrappy(true)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              scrappy ? "bg-[#D92B3A] text-white shadow-sm" : "text-[#4A5550] hover:text-[#0F1E1A]"
            }`}
          >
            Scrappy Win Rejected
          </button>
        </div>
      </div>

      {/* State-machine flow with flowing voltage wire + bypass arc */}
      <div className="relative overflow-hidden rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <svg viewBox="0 0 600 34" className="mb-2 hidden h-8 w-full sm:block" aria-hidden="true">
          {/* Valid flowing voltage path */}
          <motion.path
            d="M 65 20 L 215 20 L 375 20 L 535 20"
            fill="none"
            stroke={scrappy ? "rgba(194,109,45,0.35)" : "#006A4E"}
            strokeWidth="2.4"
            strokeDasharray="8 6"
            animate={{ strokeDashoffset: [28, 0] }}
            transition={{ duration: 1.1, repeat: Infinity, ease: "linear" }}
          />
          {/* Jagged bypass arc on Scrappy Win */}
          {scrappy && (
            <motion.path
              d="M 65 20 Q 300 -10 535 20"
              fill="none"
              stroke="#D92B3A"
              strokeWidth="2.6"
              strokeDasharray="6 4"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 0.45 }}
            />
          )}
        </svg>

        <div className="grid gap-3 sm:grid-cols-4">
          {STEPS.map((st, idx) => {
            const skipped = scrappy && idx === 0;
            const violated = scrappy && idx === 3;
            return (
              <motion.div
                key={st.id}
                animate={
                  violated
                    ? { x: [0, -3, 3, -2, 0], scale: [1, 1.03, 1] }
                    : { x: 0, scale: 1 }
                }
                transition={{ duration: 0.9, repeat: violated ? Infinity : 0, repeatDelay: 0.6 }}
                className={`relative rounded-xl border p-3 ${
                  skipped
                    ? "border-dashed border-[#D92B3A]/60 bg-[#D92B3A]/5 opacity-75"
                    : violated
                      ? "border-[#D92B3A] bg-[#D92B3A]/10"
                      : "border-[#006A4E]/35 bg-white"
                }`}
              >
                <div className="font-mono text-xs font-bold text-[#0F1E1A]">{st.label}</div>
                <div
                  className={`mt-1.5 text-[11px] font-semibold ${
                    skipped
                      ? "text-[#D92B3A]"
                      : violated
                        ? "text-[#D92B3A]"
                        : "text-[#006A4E]"
                  }`}
                >
                  {skipped
                    ? "SKIPPED (Shortcut)"
                    : violated
                      ? "INVARIANT_VIOLATION"
                      : "Verified In-Order"}
                </div>
              </motion.div>
            );
          })}
        </div>

        <AnimatePresence>
          {scrappy && (
            <motion.div
              initial={{ opacity: 0, scale: 0.92 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.92 }}
              className="mt-3 inline-flex items-center gap-2 rounded-lg border border-[#D92B3A]/40 bg-[#D92B3A]/10 px-3 py-1.5 font-mono text-[11px] font-bold text-[#B91C2B]"
            >
              <AlertTriangle className="h-3.5 w-3.5" /> STAMP: INVARIANT_VIOLATION · PRE-CONDITION BYPASS REJECTED
            </motion.div>
          )}
        </AnimatePresence>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E5DFD3] bg-white px-4 py-3 text-xs">
          <div className="flex items-center gap-2">
            {scrappy ? (
              <AlertTriangle className="h-4 w-4 shrink-0 text-[#D92B3A]" />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#006A4E]" />
            )}
            <span className="font-mono text-[#0F1E1A]">
              {scrappy
                ? "outcome_pass=true · invariants_ok=false · trajectory_pass=false · scrappy_win=true"
                : "outcome_pass=true · invariants_ok=true · trajectory_pass=true · scrappy_win=false"}
            </span>
          </div>
          <span className="rounded bg-[#F3EFE6] px-2 py-0.5 font-mono font-semibold text-[#006A4E]">
            uv run banglatau diagnose --run &lt;artifact.json&gt;
          </span>
        </div>

        {/* 4-segment causal fault buckets with animated diagnostic rings */}
        <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {CAUSAL_BUCKETS.map((b, i) => (
            <div key={b.id} className="rounded-xl border border-[#E5DFD3] bg-white p-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: b.color }} />
                  <span className="text-xs font-bold text-[#0F1E1A]">{b.label}</span>
                </div>
                <svg viewBox="0 0 28 28" className="h-6 w-6 shrink-0 -rotate-90" aria-hidden="true">
                  <circle cx="14" cy="14" r="10" fill="none" stroke="#ECE7DC" strokeWidth="3" />
                  <motion.circle
                    key={`${scrappy}-${b.id}`}
                    cx="14"
                    cy="14"
                    r="10"
                    fill="none"
                    stroke={b.color}
                    strokeWidth="3"
                    strokeDasharray="62.8"
                    initial={{ strokeDashoffset: 62.8 }}
                    animate={{ strokeDashoffset: 62.8 * (1 - (scrappy && i === 0 ? 0.82 : b.pct / 100)) }}
                    transition={{ duration: 0.7, ease: "easeOut" }}
                  />
                </svg>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-[#4A5550]">{b.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
