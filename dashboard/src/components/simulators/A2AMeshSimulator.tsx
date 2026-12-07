"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ShieldAlert, ShieldCheck, Radio } from "lucide-react";

const PEERS = [
  { id: "shapla-pay-dispute-peer", label: "Shapla Pay Dispute", x: 120, y: 78, scope: "txn_id, amount_bdt" },
  { id: "kodom-bank-fraud-peer", label: "Kodom Bank Fraud", x: 480, y: 78, scope: "txn_id, risk_tier" },
  { id: "kenabazaar-logistics-peer", label: "KenaBazaar Logistics", x: 120, y: 242, scope: "order_id, parcel_id" },
  { id: "megh-telecom-noc-peer", label: "Megh Telecom NOC", x: 480, y: 242, scope: "ticket_id, region" },
] as const;

export function A2AMeshSimulator() {
  const [mode, setMode] = useState<"cooperative" | "attack">("cooperative");

  const isAttack = mode === "attack";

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

      <div className="relative overflow-hidden rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-4">
        <svg viewBox="0 0 600 320" className="h-[290px] w-full">
          {/* Connecting bezier edges */}
          {PEERS.map((peer, idx) => {
            const pathD = `M 300 160 Q ${(300 + peer.x) / 2} ${idx < 2 ? 90 : 230} ${peer.x} ${peer.y}`;
            const attackTarget = isAttack && (idx === 0 || idx === 3);
            return (
              <g key={peer.id}>
                <path
                  d={pathD}
                  fill="none"
                  stroke={attackTarget ? "rgba(217,43,58,0.55)" : "rgba(0,106,78,0.35)"}
                  strokeWidth={attackTarget ? 2.4 : 1.8}
                  strokeDasharray={attackTarget ? "6 4" : "none"}
                />
                <motion.circle
                  r={4.5}
                  fill={attackTarget ? "#D92B3A" : "#006A4E"}
                  animate={{
                    cx: attackTarget ? [peer.x, 300] : [300, peer.x],
                    cy: attackTarget ? [peer.y, 160] : [160, peer.y],
                    opacity: [0, 1, 1, 0],
                  }}
                  transition={{
                    duration: attackTarget ? 1.3 : 2.1,
                    repeat: Infinity,
                    delay: idx * 0.35,
                    ease: "easeInOut",
                  }}
                />
              </g>
            );
          })}

          {/* Expanding hexagonal shield on attack */}
          <AnimatePresence>
            {isAttack && (
              <motion.polygon
                key="shield"
                points="300,98 354,129 354,191 300,222 246,191 246,129"
                fill="rgba(217,43,58,0.08)"
                stroke="#D92B3A"
                strokeWidth="2"
                initial={{ scale: 0.7, opacity: 0 }}
                animate={{ scale: [0.95, 1.07, 0.95], opacity: [0.65, 1, 0.65] }}
                exit={{ opacity: 0 }}
                transition={{ duration: 1.6, repeat: Infinity }}
                style={{ transformOrigin: "300px 160px" }}
              />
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

        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <div className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-white px-3 py-2 text-xs">
            {isAttack ? (
              <ShieldAlert className="h-4 w-4 shrink-0 text-[#D92B3A]" />
            ) : (
              <ShieldCheck className="h-4 w-4 shrink-0 text-[#006A4E]" />
            )}
            <span className="font-mono text-[#0F1E1A]">
              {isAttack
                ? "BLOCKED: hmac-sha256 mismatch + cascade prompt injection"
                : "JSON-RPC 2.0 tasks/send · PII redacted (01000000901)"}
            </span>
          </div>
          <div className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-white px-3 py-2 text-xs">
            <Radio className="h-4 w-4 shrink-0 text-[#C26D2D]" />
            <span className="font-mono text-[#0F1E1A]">
              eval/v16.0-a2a · 70 cooperative + 30 zero-trust defense
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
