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
import { AlponaMandala } from "@/components/motion/BanglaCulturalMotifs";

const HERO_COPY = {
  en: {
    greeting: "স্বাগতম · Built in Dhaka, Bangladesh 🇧🇩",
    eyebrow: "Sovereign AI Evaluation Observatory · v20.0.0",
    sub: "2,071 oracle-verified, policy-bound tasks across 8 synthetic Bangladeshi domains and 24 conditions (C0–C23) — uniting MCP, A2A zero-trust, formal trajectory invariants, 10-locale South Asian parity, and Merkle attestations at $0 local API cost.",
  },
  bn: {
    greeting: "স্বাগতম · ঢাকা থেকে বিশ্বমঞ্চে 🇧🇩",
    eyebrow: "সার্বভৌম এআই মূল্যায়ন অবজারভেটরি · v20.0.0",
    sub: "৮টি সিন্থেটিক বাংলাদেশি ডোমেইন ও ২৪টি শর্তে (C0–C23) ২,০৭১টি ওরাকল-যাচাইকৃত টাস্ক — MCP, A2A জিরো-ট্রাস্ট, ফরমাল ইনভ্যারিয়েন্ট, দক্ষিণ এশীয় বহু-লিপি সমতা এবং মার্কেল প্রুফ সম্পূর্ণ $0 লোকাল খরচে।",
  },
  banglish: {
    greeting: "Shagotom · Dhaka theke Bishwomonche 🇧🇩",
    eyebrow: "Sovereign AI Evaluation Observatory · v20.0.0",
    sub: "8-ti synthetic Bangladeshi domain ar 24-ti condition (C0–C23) jure 2,071 oracle-verified tasks — MCP, A2A zero-trust, formal trajectory invariants, South Asian MSPI ar Merkle proof shompurno $0 local cost-e.",
  },
} as const;

export function HeroSection({ data }: { data: ObservatoryPayload }) {
  const { langMode } = useObservatoryUI();
  const copy = HERO_COPY[langMode];

  const stats = [
    { label: "Canonical Oracle Tasks", value: data.summary.canonical_tasks, suffix: "", accent: "text-[#006A4E]" },
    { label: "Evaluation Conditions", value: data.summary.conditions_count, suffix: " (C0–C23)", accent: "text-[#D92B3A]" },
    { label: "SHA-256 Manifests", value: data.summary.manifests_count, suffix: "", accent: "text-[#C26D2D]" },
    { label: "Bilingual Circulars", value: data.summary.kb_circulars_count, suffix: "", accent: "text-[#006A4E]" },
    { label: "Synthetic Domains", value: data.summary.domains_count, suffix: " + 1", accent: "text-[#0F1E1A]" },
    { label: "Local API Cost", value: data.summary.local_api_cost_usd, prefix: "$", suffix: "", accent: "text-[#006A4E]" },
  ];

  return (
    <section id="top" className="jamdani-bg relative overflow-hidden border-b border-[#E5DFD3]">
      <ParticleConstellation />

      {/* Traditional Bengali Alpona Floral Mandala Watermark */}
      <AlponaMandala className="pointer-events-none absolute -top-28 -right-24 h-[460px] w-[460px] opacity-80 lg:h-[560px] lg:w-[560px]" />

      <div className="relative mx-auto max-w-7xl px-4 pt-12 pb-16 sm:px-6 lg:px-8 lg:pt-18">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="flex flex-wrap items-center gap-2"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-[#006A4E]/30 bg-white/90 px-3.5 py-1 font-bn text-xs font-semibold text-[#006A4E] shadow-xs">
                <span className="h-2.5 w-2.5 rounded-full bg-[#D92B3A]" />
                {copy.greeting}
              </span>
              <span className="inline-flex items-center rounded-full border border-[#C26D2D]/30 bg-[#C26D2D]/10 px-3 py-1 font-mono text-[11px] font-medium text-[#9A4E16]">
                {copy.eyebrow}
              </span>
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.08 }}
              className="mt-5 font-display text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl"
            >
              <span className="shimmer-text">BanglaTau-2000</span>
              <span className="mt-1 block text-[#0F1E1A]">Federated Living Standard</span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, delay: 0.16 }}
              className="mt-5 max-w-2xl font-bn text-base leading-relaxed text-slate-700 sm:text-lg"
            >
              {copy.sub}
            </motion.p>

            {/* Cultural Heritage Strip */}
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.22 }}
              className="mt-4 flex flex-wrap gap-2 font-bn text-xs text-slate-600"
            >
              {["লাল-সবুজ ঐতিহ্য", "জামদানি ও আলপনা", "তুই / তুমি / আপনি রেজিস্টার", "১০টি দক্ষিণ এশীয় ভাষা"].map((tag) => (
                <span
                  key={tag}
                  className="rounded-md border border-[#E5DFD3] bg-white/80 px-2.5 py-0.5 text-[11px] font-medium text-[#0F1E1A]"
                >
                  {tag}
                </span>
              ))}
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.26 }}
              className="mt-7 flex flex-wrap gap-3"
            >
              <MagneticButton
                onClick={() => document.getElementById("playground")?.scrollIntoView({ behavior: "smooth" })}
                className="inline-flex items-center gap-2 rounded-full bg-[#006A4E] px-5 py-2.5 text-sm font-semibold text-white shadow-[0_8px_24px_rgba(0,106,78,0.28)] transition hover:bg-[#00573F]"
              >
                Explore Protocol Simulators <ArrowRight className="h-4 w-4" />
              </MagneticButton>
              <MagneticButton
                onClick={() => document.getElementById("vault")?.scrollIntoView({ behavior: "smooth" })}
                className="inline-flex items-center gap-2 rounded-full border border-[#D92B3A]/35 bg-white px-5 py-2.5 font-mono text-xs font-semibold text-[#B91C2B] shadow-xs transition hover:border-[#D92B3A] hover:bg-[#D92B3A]/5"
              >
                <Terminal className="h-4 w-4 text-[#D92B3A]" /> Inspect 27 Frozen Manifests
              </MagneticButton>
            </motion.div>
          </div>

          {/* 3D Perspective Tilt Nakshi-Kantha Verification Telemetry Deck */}
          <div className="lg:col-span-5">
            <TiltCard className="nakshi-card relative overflow-hidden rounded-3xl p-6">
              <div className="flex items-center justify-between border-b border-[#E5DFD3] pb-3.5">
                <div className="flex items-center gap-2">
                  <Shield className="h-4 w-4 text-[#006A4E]" />
                  <span className="font-display text-sm font-bold text-[#0F1E1A]">
                    Live Verification Gates
                  </span>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#006A4E]/10 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#006A4E]">
                  <span className="h-1.5 w-1.5 animate-ping rounded-full bg-[#006A4E]" /> ALL GREEN
                </span>
              </div>

              <div className="mt-4 space-y-2.5">
                {data.verification_gates.map((gate, i) => (
                  <motion.div
                    key={gate.id}
                    initial={{ opacity: 0, x: 12 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.15 + i * 0.06 }}
                    className="flex items-start justify-between gap-3 rounded-xl border border-[#ECE7DC] bg-[#FAF8F4] px-3.5 py-2.5"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-mono text-xs font-semibold text-[#0F1E1A]">
                        {gate.label}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-600">{gate.detail}</div>
                    </div>
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#006A4E]" />
                  </motion.div>
                ))}
              </div>

              <div className="mt-4 rounded-xl border border-[#E5DFD3] bg-white px-3 py-2 font-mono text-[10px] text-slate-600">
                Registry Digest: <span className="font-semibold text-[#C26D2D]">{data.federation.registry_digest.slice(0, 34)}…</span>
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
              <div className={`font-display text-2xl font-extrabold sm:text-3xl ${st.accent}`}>
                <RollingCounter value={st.value} prefix={st.prefix ?? ""} suffix={st.suffix} />
              </div>
              <div className="mt-1 text-xs font-medium text-slate-600">{st.label}</div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
