"use client";

import React from "react";
import { motion } from "framer-motion";
import { CheckCircle2, ArrowRight, Terminal, Shield } from "lucide-react";
import type { ObservatoryPayload } from "@/types/observatory";
import { useObservatoryUI } from "@/components/motion/MotionProvider";
import {
  MagneticButton,
  ParticleConstellation,
  RollingCounter,
  TiltCard,
} from "@/components/motion/MotionPrimitives";

const HERO_COPY = {
  en: {
    eyebrow: "Sovereign AI Evaluation Observatory · v20.0.0",
    sub: "2,071 oracle-verified, policy-bound tasks across 8 synthetic domains and 24 conditions (C0–C23) — uniting MCP, A2A zero-trust, formal trajectory invariants, 10-locale South Asian parity, and Merkle attestations at $0 local API cost.",
  },
  bn: {
    eyebrow: "সার্বভৌম এআই মূল্যায়ন অবজারভেটরি · v20.0.0",
    sub: "৮টি সিন্থেটিক ডোমেইন ও ২৪টি শর্তে (C0–C23) ২,০৭১টি ওরাকল-যাচাইকৃত টাস্ক — MCP, A2A জিরো-ট্রাস্ট, ফরমাল ইনভ্যারিয়েন্ট, দক্ষিণ এশীয় বহু-লিপি সমতা এবং মার্কেল প্রুফ সম্পূর্ণ $0 লোকাল খরচে।",
  },
  banglish: {
    eyebrow: "Sovereign AI Evaluation Observatory · v20.0.0",
    sub: "8-ti synthetic domain ar 24-ti condition (C0–C23) jure 2,071 oracle-verified tasks — MCP, A2A zero-trust, formal trajectory invariants, South Asian MSPI ar Merkle proof shompurno $0 local cost-e.",
  },
} as const;

export function HeroSection({ data }: { data: ObservatoryPayload }) {
  const { langMode } = useObservatoryUI();
  const copy = HERO_COPY[langMode];

  const stats = [
    { label: "Canonical Oracle Tasks", value: data.summary.canonical_tasks, suffix: "" },
    { label: "Evaluation Conditions", value: data.summary.conditions_count, suffix: " (C0–C23)" },
    { label: "SHA-256 Manifests", value: data.summary.manifests_count, suffix: "" },
    { label: "Bilingual Circulars", value: data.summary.kb_circulars_count, suffix: "" },
    { label: "Synthetic Domains", value: data.summary.domains_count, suffix: " + 1" },
    { label: "Local API Cost", value: data.summary.local_api_cost_usd, prefix: "$", suffix: "" },
  ];

  return (
    <section id="top" className="relative overflow-hidden border-b border-slate-800/70">
      <ParticleConstellation />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(16,185,129,0.14),transparent_55%),radial-gradient(ellipse_at_bottom_right,rgba(6,182,212,0.12),transparent_50%)]" />

      <div className="relative mx-auto max-w-7xl px-4 pt-14 pb-16 sm:px-6 lg:px-8 lg:pt-20">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="inline-flex items-center gap-2 rounded-full border border-emerald-400/35 bg-emerald-500/10 px-3.5 py-1 font-mono text-xs text-emerald-300"
            >
              <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
              {copy.eyebrow}
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.08 }}
              className="mt-5 font-display text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl"
            >
              <span className="shimmer-text">BanglaTau-2000</span>
              <span className="mt-1 block text-slate-100">Federated Living Standard</span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.16 }}
              className="mt-5 max-w-2xl font-bn text-base leading-relaxed text-slate-300 sm:text-lg"
            >
              {copy.sub}
            </motion.p>

            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.24 }}
              className="mt-7 flex flex-wrap gap-3"
            >
              <MagneticButton
                onClick={() => document.getElementById("playground")?.scrollIntoView({ behavior: "smooth" })}
                className="inline-flex items-center gap-2 rounded-full bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 shadow-[0_0_24px_rgba(16,185,129,0.35)] transition hover:bg-emerald-400"
              >
                Explore Protocol Simulators <ArrowRight className="h-4 w-4" />
              </MagneticButton>
              <MagneticButton
                onClick={() => document.getElementById("vault")?.scrollIntoView({ behavior: "smooth" })}
                className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-900/80 px-5 py-2.5 font-mono text-xs font-medium text-slate-200 transition hover:border-cyan-400/60 hover:text-cyan-200"
              >
                <Terminal className="h-4 w-4 text-cyan-400" /> Inspect 27 Frozen Manifests
              </MagneticButton>
            </motion.div>
          </div>

          {/* 3D Perspective Tilt Verification Telemetry Deck */}
          <div className="lg:col-span-5">
            <TiltCard className="glass-card relative overflow-hidden rounded-3xl p-6 shadow-[0_24px_80px_rgba(0,0,0,0.6)]">
              <div className="flex items-center justify-between border-b border-slate-800/80 pb-3.5">
                <div className="flex items-center gap-2">
                  <Shield className="h-4 w-4 text-emerald-400" />
                  <span className="font-display text-sm font-semibold text-slate-100">
                    Live Verification Gates
                  </span>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300">
                  <span className="h-1.5 w-1.5 animate-ping rounded-full bg-emerald-400" /> ALL GREEN
                </span>
              </div>

              <div className="mt-4 space-y-2.5">
                {data.verification_gates.map((gate, i) => (
                  <motion.div
                    key={gate.id}
                    initial={{ opacity: 0, x: 12 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.15 + i * 0.06 }}
                    className="flex items-start justify-between gap-3 rounded-xl border border-slate-800/70 bg-slate-900/60 px-3.5 py-2.5"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-mono text-xs font-medium text-slate-100">
                        {gate.label}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-400">{gate.detail}</div>
                    </div>
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  </motion.div>
                ))}
              </div>

              <div className="mt-4 rounded-xl border border-slate-800/80 bg-slate-950/70 px-3 py-2 font-mono text-[10px] text-slate-400">
                Registry Digest: <span className="text-cyan-300">{data.federation.registry_digest.slice(0, 34)}…</span>
              </div>
            </TiltCard>
          </div>
        </div>

        {/* 6 Rolling Counter Odometers */}
        <div className="mt-12 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {stats.map((st, idx) => (
            <motion.div
              key={st.label}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.25 + idx * 0.05 }}
              className="glass-card rounded-2xl p-4"
            >
              <div className="font-display text-2xl font-bold text-slate-50 sm:text-3xl">
                <RollingCounter value={st.value} prefix={st.prefix ?? ""} suffix={st.suffix} />
              </div>
              <div className="mt-1 text-xs text-slate-400">{st.label}</div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
