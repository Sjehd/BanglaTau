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
  { id: "model_reasoning", label: "Model Reasoning", color: "#F59E0B", desc: "Skipped pre-conditions or flawed policy logic" },
  { id: "prompt_scaffold", label: "Prompt / Scaffold", color: "#06B6D4", desc: "Max-steps exhaustion or address-form/script errors" },
  { id: "tool_schema_mismatch", label: "Tool Schema", color: "#F43F5E", desc: "Invalid Pydantic args or unknown tool calls" },
  { id: "language_dialect_parsing", label: "Language / Dialect", color: "#10B981", desc: "Bangla/Banglish numeral or entity misparse" },
] as const;

export function CausalInvariantSimulator() {
  const [scrappy, setScrappy] = useState<boolean>(false);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="font-display text-lg font-semibold text-slate-100">
            C20 · Formal State-Machine Invariants &amp; Scrappy-Win Tracer
          </h4>
          <p className="text-sm text-slate-400">
            Separates <code className="font-mono text-emerald-300">outcome_pass</code> (final DB hash) from{" "}
            <code className="font-mono text-amber-300">trajectory_pass</code> (100% pre-condition compliance).
          </p>
        </div>
        <div className="flex rounded-full border border-slate-700/70 bg-slate-900/80 p-1">
          <button
            type="button"
            onClick={() => setScrappy(false)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
              !scrappy ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/50" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Trajectory Pass
          </button>
          <button
            type="button"
            onClick={() => setScrappy(true)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
              scrappy ? "bg-amber-500/20 text-amber-300 ring-1 ring-amber-400/50" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Scrappy Win Rejected
          </button>
        </div>
      </div>

      {/* State-machine flow */}
      <div className="rounded-2xl border border-slate-800/80 bg-[#070B14] p-5">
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
                    ? "border-dashed border-rose-500/60 bg-rose-950/20 opacity-60"
                    : violated
                      ? "border-amber-400/70 bg-amber-950/30"
                      : "border-emerald-500/40 bg-emerald-950/20"
                }`}
              >
                <div className="font-mono text-xs font-semibold text-slate-200">{st.label}</div>
                <div className="mt-1.5 text-[11px] text-slate-400">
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

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3 text-xs">
          <div className="flex items-center gap-2">
            {scrappy ? (
              <AlertTriangle className="h-4 w-4 text-amber-400" />
            ) : (
              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            )}
            <span className="font-mono text-slate-200">
              {scrappy
                ? "outcome_pass=true · invariants_ok=false · trajectory_pass=false · scrappy_win=true"
                : "outcome_pass=true · invariants_ok=true · trajectory_pass=true · scrappy_win=false"}
            </span>
          </div>
          <span className="font-mono text-cyan-300">uv run banglatau diagnose --run &lt;artifact.json&gt;</span>
        </div>

        {/* 4-segment causal fault buckets */}
        <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {CAUSAL_BUCKETS.map((b) => (
            <div key={b.id} className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-3">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: b.color }} />
                <span className="text-xs font-semibold text-slate-200">{b.label}</span>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{b.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
