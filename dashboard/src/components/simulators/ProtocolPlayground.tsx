"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { A2AMeshSimulator } from "./A2AMeshSimulator";
import { CausalInvariantSimulator } from "./CausalInvariantSimulator";
import { SouthAsiaScriptSimulator } from "./SouthAsiaScriptSimulator";
import { MerkleAndPiiSimulator } from "./MerkleAndPiiSimulator";
import { B2BEscrowSimulator } from "./B2BEscrowSimulator";

const TABS = [
  { id: "a2a", label: "C19 · A2A Zero-Trust" },
  { id: "causal", label: "C20 · Causal Invariants" },
  { id: "southasia", label: "C21 · 10-Locale MSPI" },
  { id: "merkle", label: "C15/C22/C23 · Merkle & PII" },
  { id: "b2b", label: "C16/C17 · B2B & Drift" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export function ProtocolPlayground() {
  const [active, setActive] = useState<TabId>("a2a");

  return (
    <section id="playground" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="font-mono text-xs uppercase tracking-widest text-cyan-400">
            Interactive Deterministic Architecture
          </span>
          <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
            Live Protocol Simulators
          </h2>
          <p className="mt-2 max-w-2xl text-sm text-slate-400">
            Explore BanglaTau&apos;s v11.0–v20.0 evaluation mechanics interactively. All simulations are
            deterministic protocol demonstrations — zero fabricated model scores.
          </p>
        </div>
      </div>

      <div className="mb-6 flex flex-wrap gap-2">
        {TABS.map((tab) => {
          const isCurrent = tab.id === active;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActive(tab.id)}
              className={`relative rounded-full px-4 py-2 font-mono text-xs font-medium transition ${
                isCurrent ? "text-slate-50" : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {isCurrent && (
                <motion.span
                  layoutId="playground-tab-pill"
                  transition={{ type: "spring", stiffness: 360, damping: 30 }}
                  className="absolute inset-0 rounded-full border border-emerald-400/50 bg-emerald-500/15"
                />
              )}
              <span className="relative z-10">{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="glass-card rounded-3xl p-5 sm:p-7">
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
