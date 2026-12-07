"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Fingerprint, ScanLine, ShieldCheck } from "lucide-react";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const LEAVES = [
  { idx: 0, label: "Turn 0 · verify_identity", hash: "sha256:9f2a...41c0", dbHash: "sha256:a101...e9" },
  { idx: 1, label: "Turn 1 · query_csv", hash: "sha256:3b8d...77e2", dbHash: "sha256:a101...e9" },
  { idx: 2, label: "Turn 2 · parse_bangla_pdf", hash: "sha256:7c1e...b04a", dbHash: "sha256:a101...e9" },
  { idx: 3, label: "Turn 3 · create_dispute", hash: "sha256:d45f...19a8", dbHash: "sha256:c942...0f" },
] as const;

export function MerkleAndPiiSimulator() {
  const { cinemaAutoPlay, emitSpark } = useObservatoryUI();
  const [selectedLeaf, setSelectedLeaf] = useState<number>(3);
  const [scrubbed, setScrubbed] = useState<boolean>(true);

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const t = window.setInterval(() => {
      setSelectedLeaf((l) => (l + 1) % LEAVES.length);
      setScrubbed((s) => !s);
    }, 2400);
    return () => window.clearInterval(t);
  }, [cinemaAutoPlay]);

  const leftActive = selectedLeaf <= 1;

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      {/* Merkle Tree Visualizer with Bottom-Up Golden Pulse */}
      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex items-center justify-between">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-bold text-[#0F1E1A]">
            <Fingerprint className="h-4 w-4 text-[#C26D2D]" /> C15/C23 Binary SHA-256 Merkle Proof
          </h4>
          <span className="font-mono text-[11px] font-semibold text-[#C26D2D]">Click any leaf</span>
        </div>

        <div className="mt-4 flex flex-col items-center gap-3">
          <motion.div
            key={`root-${selectedLeaf}`}
            initial={{ scale: 0.94, boxShadow: "0 0 0px rgba(0,106,78,0)" }}
            animate={{
              scale: [0.96, 1.04, 1],
              boxShadow: ["0 0 0px rgba(0,106,78,0)", "0 0 22px rgba(0,106,78,0.4)", "0 0 6px rgba(194,109,45,0.2)"],
            }}
            transition={{ duration: 0.65, delay: 0.25 }}
            className="relative rounded-xl border border-[#006A4E]/55 bg-white px-4 py-2 text-center shadow-xs"
          >
            <div className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-[#006A4E]">
              <ShieldCheck className="h-3 w-3" /> VERIFIED MERKLE ROOT (ZERO PII)
            </div>
            <div className="font-mono text-xs font-bold text-[#0F1E1A]">sha256:f8c4e1...90a2b7</div>
          </motion.div>

          <div className="grid w-full grid-cols-2 gap-3">
            {[
              { label: "Branch H(0|1)", active: leftActive, hash: "sha256:41b9...2c" },
              { label: "Branch H(2|3)", active: !leftActive, hash: "sha256:8e3a...6f" },
            ].map((br) => (
              <motion.div
                key={`${br.label}-${selectedLeaf}`}
                animate={
                  br.active
                    ? { scale: [0.98, 1.03, 1], borderColor: "#C26D2D" }
                    : { scale: 1 }
                }
                transition={{ duration: 0.45, delay: 0.12 }}
                className={`rounded-xl border px-3 py-2 text-center transition ${
                  br.active
                    ? "border-[#C26D2D] bg-[#C26D2D]/12 text-[#9A521D]"
                    : "border-[#E5DFD3] bg-white text-[#5C6B64]"
                }`}
              >
                <div className="text-[11px] font-bold">{br.label}</div>
                <div className="font-mono text-[10px]">{br.hash}</div>
              </motion.div>
            ))}
          </div>

          <div className="grid w-full grid-cols-2 gap-2">
            {LEAVES.map((leaf) => {
              const active = leaf.idx === selectedLeaf;
              return (
                <button
                  key={leaf.idx}
                  type="button"
                  onClick={(e) => {
                    setSelectedLeaf(leaf.idx);
                    emitSpark(e.clientX, e.clientY);
                  }}
                  className={`rounded-xl border p-2.5 text-left transition ${
                    active
                      ? "border-[#006A4E] bg-[#006A4E] text-white shadow-sm"
                      : "border-[#E5DFD3] bg-white text-[#0F1E1A] hover:border-[#006A4E]/45"
                  }`}
                >
                  <div className="font-mono text-[11px] font-bold">{leaf.label}</div>
                  <div className={`mt-0.5 font-mono text-[10px] ${active ? "text-emerald-100" : "text-[#5C6B64]"}`}>
                    {leaf.hash}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* C22 Live PII Scrubber with Continuous Laser Scan-Beam */}
      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex items-center justify-between gap-2">
          <h4 className="inline-flex items-center gap-2 font-display text-base font-bold text-[#0F1E1A]">
            <ScanLine className="h-4 w-4 text-[#006A4E]" /> C22 Live PII Scrubber Sweep
          </h4>
          <button
            type="button"
            onClick={(e) => {
              setScrubbed((s) => !s);
              emitSpark(e.clientX, e.clientY);
            }}
            className="rounded-full bg-[#006A4E] px-3.5 py-1 font-mono text-xs font-semibold text-white transition hover:bg-[#00553E]"
          >
            {scrubbed ? "Show Raw Synthetic Input" : "Run Scrubber Sweep"}
          </button>
        </div>

        <div className="relative mt-4 overflow-hidden rounded-xl border border-[#0F1E1A]/15 bg-[#0F1E1A] p-4 font-mono text-xs leading-relaxed">
          {/* Continuous scanning emerald laser beam */}
          <motion.div
            animate={{ y: [0, 155, 0] }}
            transition={{ duration: 3.4, repeat: Infinity, ease: "easeInOut" }}
            className={`pointer-events-none absolute inset-x-0 top-0 h-[2px] ${
              scrubbed
                ? "bg-gradient-to-r from-transparent via-emerald-400 to-transparent shadow-[0_0_16px_#34D399]"
                : "bg-gradient-to-r from-transparent via-rose-400 to-transparent shadow-[0_0_16px_#FB7185]"
            }`}
          />
          <div className="text-[10px] uppercase tracking-wider text-emerald-300/80">
            {scrubbed ? "After banglatau replay-import (Zero PII)" : "Before Scrubbing (Synthetic Raw Trace)"}
          </div>
          <motion.pre
            key={scrubbed ? "clean" : "raw"}
            initial={{ opacity: 0.4, filter: "blur(2px)" }}
            animate={{ opacity: 1, filter: "blur(0px)" }}
            transition={{ duration: 0.3 }}
            className={`mt-2 whitespace-pre-wrap ${scrubbed ? "text-emerald-100" : "text-rose-200"}`}
          >
            {scrubbed
              ? `{\n  "domain": "mfs",\n  "customer_name": "Synthetic Citizen 1",\n  "phone": "01000000901",\n  "nid": "NID-SYNTH-4821",\n  "pin": "***REDACTED***",\n  "txn_id": "TXN-9001"\n}`
              : `{\n  "domain": "mfs",\n  "customer_name": "Synthetic Raw Name",\n  "phone": "+8801700000001",\n  "nid": "1990123456789",\n  "pin": "4321",\n  "txn_id": "TXN-9001"\n}`}
          </motion.pre>
        </div>

        <p className="mt-3 text-xs text-[#4A5550]">
          Deterministic per-batch pseudonymization preserves cross-turn referential integrity while stripping real
          phone numbers, 10/13/17-digit NIDs, bank accounts, emails, and credentials.
        </p>
      </div>
    </div>
  );
}
