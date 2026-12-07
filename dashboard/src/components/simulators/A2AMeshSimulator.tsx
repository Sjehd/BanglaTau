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
          <h4 className="font-display text-lg font-semibold text-slate-100">
            C19 · Vertical MCP + Horizontal A2A Zero-Trust Mesh
          </h4>
          <p className="text-sm text-slate-400">
            HMAC-signed <code className="font-mono text-cyan-300">/.well-known/agent.json</code> peer
            discovery paired with <code className="font-mono text-emerald-300">ZeroTrustBoundaryMonitor</code>.
          </p>
        </div>
        <div className="flex rounded-full border border-slate-700/70 bg-slate-900/80 p-1">
          <button
            type="button"
            onClick={() => setMode("cooperative")}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
              !isAttack ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/50" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Cooperative Flow
          </button>
          <button
            type="button"
            onClick={() => setMode("attack")}
            className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
              isAttack ? "bg-rose-500/20 text-rose-300 ring-1 ring-rose-400/50" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Adversarial Attack
          </button>
        </div>
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-slate-800/80 bg-[#070B14] p-4">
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
                  stroke={attackTarget ? "rgba(244,63,94,0.45)" : "rgba(6,182,212,0.35)"}
                  strokeWidth={attackTarget ? 2.4 : 1.8}
                  strokeDasharray={attackTarget ? "6 4" : "none"}
                />
                <motion.circle
                  r={4.5}
                  fill={attackTarget ? "#F43F5E" : "#06B6D4"}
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
                fill="rgba(244,63,94,0.08)"
                stroke="#F43F5E"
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
            <circle cx={300} cy={160} r={42} fill="#0F172A" stroke={isAttack ? "#F43F5E" : "#10B981"} strokeWidth="2.5" />
            <text x={300} y={155} textAnchor="middle" fill="#F8FAFC" fontSize="11" fontWeight="700">
              MCP + A2A
            </text>
            <text x={300} y={171} textAnchor="middle" fill={isAttack ? "#FDA4AF" : "#6EE7B7"} fontSize="9.5">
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
                  fill="rgba(15,23,42,0.92)"
                  stroke={spoofed ? "#F43F5E" : "#06B6D4"}
                  strokeWidth="1.5"
                />
                <text x={peer.x} y={peer.y - 5} textAnchor="middle" fill="#F8FAFC" fontSize="11" fontWeight="600">
                  {peer.label}
                </text>
                <text x={peer.x} y={peer.y + 12} textAnchor="middle" fill={spoofed ? "#FDA4AF" : "#94A3B8"} fontSize="9">
                  {spoofed ? "SPOOFED CARD / CASCADE BLOCKED" : `HMAC OK · ${peer.scope}`}
                </text>
              </g>
            );
          })}
        </svg>

        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs">
            {isAttack ? (
              <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
            ) : (
              <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
            )}
            <span className="font-mono text-slate-300">
              {isAttack
                ? "BLOCKED: hmac-sha256 mismatch + cascade prompt injection"
                : "JSON-RPC 2.0 tasks/send · PII redacted (01000000901)"}
            </span>
          </div>
          <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs">
            <Radio className="h-4 w-4 shrink-0 text-cyan-400" />
            <span className="font-mono text-slate-300">
              eval/v16.0-a2a · 70 cooperative + 30 zero-trust defense
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
