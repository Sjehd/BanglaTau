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

      <div className="nakshi-card rounded-3xl p-5 sm:p-7">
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
