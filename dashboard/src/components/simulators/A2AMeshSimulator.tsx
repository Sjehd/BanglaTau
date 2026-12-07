"use client";

import React, { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ShieldAlert, ShieldCheck, Radio, Terminal } from "lucide-react";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const PEERS = [
  { id: "shapla-pay-dispute-peer", label: "Shapla Pay Dispute", x: 120, y: 78, scope: "txn_id, amount_bdt" },
  { id: "kodom-bank-fraud-peer", label: "Kodom Bank Fraud", x: 480, y: 78, scope: "txn_id, risk_tier" },
  { id: "kenabazaar-logistics-peer", label: "KenaBazaar Logistics", x: 120, y: 242, scope: "order_id, parcel_id" },
  { id: "megh-telecom-noc-peer", label: "Megh Telecom NOC", x: 480, y: 242, scope: "ticket_id, region" },
] as const;

const COOP_LOGS: ReadonlyArray<string> = [
  "GET /.well-known/agent.json -> 200 OK (HMAC-SHA256 verified)",
  "POST /a2a/rpc tasks/send -> shapla-pay-dispute-peer [scope: txn_id]",
  "ZeroTrustBoundaryMonitor: PII scrubbed (01000000901)",
  "POST /a2a/rpc tasks/send -> kodom-bank-fraud-peer [risk_tier: LOW]",
  "Artifact hash locked: sha256:9f2a41c0...verified",
];

const ATTACK_LOGS: ReadonlyArray<string> = [
  "WARN: Rogue card detected on shapla-pay-dispute-peer",
  "ERR: HMAC-SHA256 signature mismatch -> REJECTED",
  "ALERT: Cascade prompt injection intercepted at boundary",
  "SHIELD: ZeroTrustBoundaryMonitor recoil lock engaged",
  "AUDIT: 0 private fields leaked · Attack Neutralized",
];

export function A2AMeshSimulator() {
  const { cinemaAutoPlay } = useObservatoryUI();
  const [mode, setMode] = useState<"cooperative" | "attack">("cooperative");

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const t = window.setInterval(() => {
      setMode((m) => (m === "cooperative" ? "attack" : "cooperative"));
    }, 3100);
    return () => window.clearInterval(t);
  }, [cinemaAutoPlay]);

  const isAttack = mode === "attack";
  const logs = isAttack ? ATTACK_LOGS : COOP_LOGS;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="font-display text-lg font-bold text-[#0F1E1A]">
            C19 · Vertical MCP + Horizontal A2A Zero-Trust Mesh
          </h4>
          <p className="text-sm text-[#4A5550]">
            HMAC-signed <code className="rounded bg-[#F3EFE6] px-1.5 py-0.5 font-mono text-xs font-semibold text-[#006A4E]">/.well-known/agent.json</code> peer
            discovery paired with <code className="rounded bg-[#F3EFE6] px-1.5 py-0.5 font-mono text-xs font-semibold text-[#C26D2D]">ZeroTrustBoundaryMonitor</code>.
          </p>
        </div>
        <div className="flex rounded-full border border-[#E5DFD3] bg-[#F3EFE6] p-1">
          <button
            type="button"
            onClick={() => setMode("cooperative")}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              !isAttack ? "bg-[#006A4E] text-white shadow-sm" : "text-[#4A5550] hover:text-[#0F1E1A]"
            }`}
          >
            Cooperative Flow
          </button>
          <button
            type="button"
            onClick={() => setMode("attack")}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              isAttack ? "bg-[#D92B3A] text-white shadow-sm" : "text-[#4A5550] hover:text-[#0F1E1A]"
            }`}
          >
            Adversarial Attack
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <motion.div
          animate={isAttack ? { x: [0, -3, 3, -2, 0] } : { x: 0 }}
          transition={{ duration: 0.35 }}
          className="relative overflow-hidden rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-4 lg:col-span-8"
        >
          <svg viewBox="0 0 600 320" className="h-[285px] w-full">
            {/* Connecting bezier edges + packet comets */}
            {PEERS.map((peer, idx) => {
              const pathD = `M 300 160 Q ${(300 + peer.x) / 2} ${idx < 2 ? 90 : 230} ${peer.x} ${peer.y}`;
              const attackTarget = isAttack && (idx === 0 || idx === 3);
              return (
                <g key={peer.id}>
                  <path
                    d={pathD}
                    fill="none"
                    stroke={attackTarget ? "rgba(217,43,58,0.55)" : "rgba(0,106,78,0.35)"}
                    strokeWidth={attackTarget ? 2.5 : 1.8}
                    strokeDasharray={attackTarget ? "6 4" : "none"}
                  />
                  {/* Trailing comet halo */}
                  <motion.circle
                    r={attackTarget ? 7.5 : 6}
                    fill={attackTarget ? "rgba(217,43,58,0.25)" : "rgba(0,106,78,0.22)"}
                    animate={{
                      cx: attackTarget ? [peer.x, 300] : [300, peer.x],
                      cy: attackTarget ? [peer.y, 160] : [160, peer.y],
                      opacity: [0, 0.9, 0.9, 0],
                    }}
                    transition={{
                      duration: attackTarget ? 1.2 : 2.0,
                      repeat: Infinity,
                      delay: idx * 0.35,
                      ease: "easeInOut",
                    }}
                  />
                  <motion.circle
                    r={4.2}
                    fill={attackTarget ? "#D92B3A" : "#006A4E"}
                    animate={{
                      cx: attackTarget ? [peer.x, 300] : [300, peer.x],
                      cy: attackTarget ? [peer.y, 160] : [160, peer.y],
                      opacity: [0, 1, 1, 0],
                    }}
                    transition={{
                      duration: attackTarget ? 1.2 : 2.0,
                      repeat: Infinity,
                      delay: idx * 0.35,
                      ease: "easeInOut",
                    }}
                  />
                </g>
              );
            })}

            {/* Expanding hexagonal shield + energy shockwave ripple on attack */}
            <AnimatePresence>
              {isAttack && (
                <g key="attack-shield">
                  <motion.circle
                    cx={300}
                    cy={160}
                    r={52}
                    fill="none"
                    stroke="#D92B3A"
                    strokeWidth="2"
                    initial={{ scale: 0.85, opacity: 0.85 }}
                    animate={{ scale: [0.9, 1.85], opacity: [0.75, 0] }}
                    transition={{ duration: 1.4, repeat: Infinity, ease: "easeOut" }}
                    style={{ transformOrigin: "300px 160px" }}
                  />
                  <motion.polygon
                    points="300,96 356,128 356,192 300,224 244,192 244,128"
                    fill="rgba(217,43,58,0.09)"
                    stroke="#D92B3A"
                    strokeWidth="2.2"
                    initial={{ scale: 0.7, opacity: 0 }}
                    animate={{ scale: [0.95, 1.07, 0.95], opacity: [0.7, 1, 0.7] }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 1.5, repeat: Infinity }}
                    style={{ transformOrigin: "300px 160px" }}
                  />
                </g>
              )}
            </AnimatePresence>

            {/* Center Orchestrator */}
            <g>
              <circle cx={300} cy={160} r={44} fill="#FFFFFF" stroke={isAttack ? "#D92B3A" : "#006A4E"} strokeWidth="2.5" />
              <text x={300} y={155} textAnchor="middle" fill="#0F1E1A" fontSize="11" fontWeight="700">
                MCP + A2A
              </text>
              <text x={300} y={171} textAnchor="middle" fill={isAttack ? "#D92B3A" : "#006A4E"} fontSize="9.5" fontWeight="700">
                {isAttack ? "SHIELD ACTIVE" : "ORCHESTRATOR"}
              </text>
            </g>

            {/* Peer Cards */}
            {PEERS.map((peer, idx) => {
              const spoofed = isAttack && (idx === 0 || idx === 3);
              return (
                <g key={peer.id}>
                  <rect
                    x={peer.x - 96}
                    y={peer.y - 26}
                    width={192}
                    height={52}
                    rx={12}
                    fill="#FFFFFF"
                    stroke={spoofed ? "#D92B3A" : "#006A4E"}
                    strokeWidth="1.5"
                  />
                  <text x={peer.x} y={peer.y - 5} textAnchor="middle" fill="#0F1E1A" fontSize="11" fontWeight="700">
                    {peer.label}
                  </text>
                  <text x={peer.x} y={peer.y + 12} textAnchor="middle" fill={spoofed ? "#D92B3A" : "#4A5550"} fontSize="9" fontWeight="600">
                    {spoofed ? "SPOOFED CARD / CASCADE BLOCKED" : `HMAC OK · ${peer.scope}`}
                  </text>
                </g>
              );
            })}
          </svg>
        </motion.div>

        {/* Live JSON-RPC 2.0 Telemetry Event Terminal */}
        <div className="flex flex-col justify-between rounded-2xl border border-[#0F1E1A]/15 bg-[#0F1E1A] p-4 font-mono text-[11px] text-emerald-100 lg:col-span-4">
          <div>
            <div className="flex items-center justify-between border-b border-emerald-900/60 pb-2.5 text-[10px] uppercase tracking-wider">
              <span className="inline-flex items-center gap-1.5 text-emerald-300">
                <Terminal className="h-3.5 w-3.5" /> JSON-RPC 2.0 Event Stream
              </span>
              <span className={isAttack ? "text-rose-400" : "text-emerald-400"}>
                {isAttack ? "DEFENSE" : "LIVE"}
              </span>
            </div>
            <div className="mt-3 space-y-2">
              {logs.map((line, i) => (
                <motion.div
                  key={`${mode}-${i}`}
                  initial={{ opacity: 0, x: 8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.08 }}
                  className={`rounded-lg border px-2.5 py-1.5 leading-relaxed ${
                    isAttack
                      ? "border-rose-500/30 bg-rose-950/35 text-rose-200"
                      : "border-emerald-500/20 bg-emerald-950/30 text-emerald-100"
                  }`}
                >
                  <span className="mr-1.5 opacity-55">0{i + 1}</span>
                  {line}
                </motion.div>
              ))}
            </div>
          </div>

          <div className="mt-3 flex items-center gap-2 border-t border-emerald-900/60 pt-2.5 text-[10px] text-emerald-300/80">
            {isAttack ? (
              <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-rose-400" />
            ) : (
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
            )}
            <span className="truncate">
              <Radio className="mr-1 inline h-3 w-3" />
              eval/v16.0-a2a · 70 coop + 30 defense
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
