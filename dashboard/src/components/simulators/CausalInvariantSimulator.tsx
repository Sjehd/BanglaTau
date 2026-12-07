"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, CheckCircle2 } from "lucide-react";

const STEPS = [
  { id: "verify_identity", label: "1. verify_identity", required: true },
  { id: "get_order", label: "2. get_order", required: true },
  { id: "get_fee_schedule", label: "3. get_fee_schedule", required: true },
  { id: "execute_refund", label: "4. execute_refund", required: false },
] as const;

const CAUSAL_BUCKETS = [
  { id: "model_reasoning", label: "Model Reasoning", color: "#C26D2D", desc: "Skipped pre-conditions or flawed policy logic" },
  { id: "prompt_scaffold", label: "Prompt / Scaffold", color: "#006A4E", desc: "Max-steps exhaustion or address-form/script errors" },
  { id: "tool_schema_mismatch", label: "Tool Schema", color: "#D92B3A", desc: "Invalid Pydantic args or unknown tool calls" },
  { id: "language_dialect_parsing", label: "Language / Dialect", color: "#059669", desc: "Bangla/Banglish numeral or entity misparse" },
] as const;

export function CausalInvariantSimulator() {
  const [scrappy, setScrappy] = useState<boolean>(false);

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

      {/* State-machine flow */}
      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="grid gap-3 sm:grid-cols-4">
          {STEPS.map((st, idx) => {
            const skipped = scrappy && idx === 0;
            const violated = scrappy && idx === 3;
            return (
              <motion.div
                key={st.id}
                animate={{
                  scale: violated ? [1, 1.03, 1] : 1,
                }}
                transition={{ duration: 1.2, repeat: violated ? Infinity : 0 }}
                className={`relative rounded-xl border p-3 ${
                  skipped
                    ? "border-dashed border-[#D92B3A]/60 bg-[#D92B3A]/5 opacity-75"
                    : violated
                      ? "border-[#C26D2D] bg-[#C26D2D]/10"
                      : "border-[#006A4E]/35 bg-white"
                }`}
              >
                <div className="font-mono text-xs font-bold text-[#0F1E1A]">{st.label}</div>
                <div
                  className={`mt-1.5 text-[11px] font-semibold ${
                    skipped
                      ? "text-[#D92B3A]"
                      : violated
                        ? "text-[#C26D2D]"
                        : "text-[#006A4E]"
                  }`}
                >
                  {skipped
                    ? "SKIPPED (Shortcut)"
                    : violated
                      ? "INVARIANT VIOLATED"
                      : "Verified In-Order"}
                </div>
              </motion.div>
            );
          })}
        </div>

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

        {/* 4-segment causal fault buckets */}
        <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {CAUSAL_BUCKETS.map((b) => (
            <div key={b.id} className="rounded-xl border border-[#E5DFD3] bg-white p-3">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: b.color }} />
                <span className="text-xs font-bold text-[#0F1E1A]">{b.label}</span>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-[#4A5550]">{b.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
