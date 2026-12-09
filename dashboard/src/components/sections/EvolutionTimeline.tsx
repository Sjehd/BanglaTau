"use client";

import React, { useRef, useState } from "react";
import { motion, useScroll, useSpring, useTransform } from "framer-motion";
import type { ObservatoryPayload } from "@/types/observatory";
import { HoloTiltCard } from "@/components/motion/HoloTiltCard";
import { BorderBeam } from "@/components/motion/BorderBeam";

export function EvolutionTimeline({ data }: { data: ObservatoryPayload }) {
  const [activeIdx, setActiveIdx] = useState<number>(data.milestones.length - 1);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const railRef = useRef<HTMLDivElement | null>(null);

  const { scrollYProgress } = useScroll({
    target: railRef,
    offset: ["start 80%", "end 45%"],
  });
  const smoothProgress = useSpring(scrollYProgress, { stiffness: 160, damping: 26 });
  const cometTop = useTransform(smoothProgress, [0, 1], ["4%", "96%"]);

  const milestones = data.milestones;
  const maxTasks = Math.max(1, ...milestones.map((m) => m.cumulative_tasks));

  const chartW = 540;
  const chartH = 210;
  const padX = 24;
  const padY = 20;
  const points = milestones.map((m, i) => {
    const x = padX + (i / Math.max(1, milestones.length - 1)) * (chartW - padX * 2);
    const y = chartH - padY - (m.cumulative_tasks / maxTasks) * (chartH - padY * 2);
    return { x, y, m };
  });

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
  const lastPt = points[points.length - 1];
  const firstPt = points[0];
  const areaPath =
    firstPt && lastPt
      ? `${linePath} L ${lastPt.x.toFixed(1)} ${chartH - padY} L ${firstPt.x.toFixed(1)} ${chartH - padY} Z`
      : "";

  const displayIdx = hoverIdx ?? activeIdx;
  const current = milestones[displayIdx] ?? milestones[0];
  const activePoint = points[displayIdx] ?? points[0];

  return (
    <section id="evolution" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mb-8">
        <span className="font-mono text-xs font-semibold uppercase tracking-widest text-[#006A4E]">
          v1.0 → v21.0 Longitudinal Growth
        </span>
        <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-[#0F1E1A] sm:text-4xl">
          Evolution Rail &amp; Cumulative Scale
        </h2>
      </div>

      <div className="grid gap-8 lg:grid-cols-12">
        {/* Dual-layer neon laser spine + milestone cards */}
        <div ref={railRef} className="relative pl-6 lg:col-span-6">
          <div
            aria-hidden="true"
            className="absolute top-3 bottom-3 left-2 w-[3px] rounded-full bg-[#E5DFD3]"
          >
            <motion.div
              style={{ scaleY: smoothProgress, transformOrigin: "50% 0%" }}
              className="h-full w-full rounded-full bg-gradient-to-b from-[#006A4E] via-[#D92B3A] to-[#C26D2D]"
            />
            <motion.span
              style={{ top: cometTop }}
              className="absolute -left-[4.5px] h-3 w-3 rounded-full border-2 border-white bg-[#D92B3A] shadow-[0_0_12px_rgba(217,43,58,0.8)]"
            />
          </div>

          <div className="space-y-2.5">
            {milestones.map((m, idx) => {
              const isSel = idx === activeIdx;
              return (
                <motion.button
                  key={m.release}
                  type="button"
                  onClick={() => setActiveIdx(idx)}
                  onMouseEnter={() => setHoverIdx(idx)}
                  onMouseLeave={() => setHoverIdx(null)}
                  initial={{ opacity: 0, x: idx % 2 === 0 ? -14 : 14 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true, amount: 0.2 }}
                  whileHover={{ x: 5 }}
                  transition={{ duration: 0.35 }}
                  className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3 text-left transition ${
                    isSel
                      ? "border-[#006A4E] bg-[#006A4E]/8 shadow-sm"
                      : "border-[#E5DFD3] bg-white/90 hover:border-[#006A4E]/45"
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[#006A4E]">{m.release}</span>
                      <span className="font-display text-sm font-semibold text-[#0F1E1A]">{m.codename}</span>
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-500">{m.conditions}</div>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-sm font-bold text-[#0F1E1A]">
                      {m.cumulative_tasks.toLocaleString()}
                    </div>
                    <div className="font-mono text-[10px] font-semibold text-[#D92B3A]">+{m.added_tasks} tasks</div>
                  </div>
                </motion.button>
              );
            })}
          </div>
        </div>

        <div className="lg:col-span-6">
          <HoloTiltCard className="nakshi-card sticky top-20 overflow-hidden rounded-3xl p-6">
            <BorderBeam variant="terracotta" />

            <div className="flex items-center justify-between">
              <div>
                <div className="font-mono text-xs font-semibold text-[#C26D2D]">{current?.release}</div>
                <h3 className="font-display text-xl font-bold text-[#0F1E1A]">{current?.codename}</h3>
              </div>
              <div className="rounded-xl border border-[#006A4E]/25 bg-[#006A4E]/10 px-3 py-1.5 font-mono text-sm font-bold text-[#006A4E]">
                {current?.cumulative_tasks.toLocaleString()} tasks
              </div>
            </div>

            <div className="mt-5 overflow-hidden rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-3">
              <svg viewBox={`0 0 ${chartW} ${chartH}`} className="h-[210px] w-full">
                <defs>
                  <linearGradient id="growthFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#006A4E" stopOpacity="0.32" />
                    <stop offset="100%" stopColor="#C26D2D" stopOpacity="0.03" />
                  </linearGradient>
                </defs>
                <path d={areaPath} fill="url(#growthFill)" />

                {/* Vertical crosshair scrub line */}
                {activePoint && (
                  <line
                    x1={activePoint.x}
                    y1={padY}
                    x2={activePoint.x}
                    y2={chartH - padY}
                    stroke="#D92B3A"
                    strokeWidth="1.2"
                    strokeDasharray="4 4"
                    opacity="0.55"
                  />
                )}

                <motion.path
                  d={linePath}
                  fill="none"
                  stroke="#006A4E"
                  strokeWidth="2.8"
                  initial={{ pathLength: 0 }}
                  whileInView={{ pathLength: 1 }}
                  viewport={{ once: true, amount: 0.3 }}
                  transition={{ duration: 1.2, ease: "easeInOut" }}
                />

                {points.map((pt, idx) => {
                  const sel = idx === displayIdx;
                  return (
                    <g
                      key={pt.m.release}
                      onClick={() => setActiveIdx(idx)}
                      onMouseEnter={() => setHoverIdx(idx)}
                      onMouseLeave={() => setHoverIdx(null)}
                      className="cursor-pointer"
                    >
                      {sel && (
                        <motion.circle
                          cx={pt.x}
                          cy={pt.y}
                          r={12}
                          fill="rgba(217,43,58,0.18)"
                          animate={{ scale: [0.85, 1.35, 0.85], opacity: [0.6, 0.15, 0.6] }}
                          transition={{ duration: 1.6, repeat: Infinity }}
                          style={{ transformOrigin: `${pt.x}px ${pt.y}px` }}
                        />
                      )}
                      <circle
                        cx={pt.x}
                        cy={pt.y}
                        r={sel ? 6.5 : 3.8}
                        fill={sel ? "#D92B3A" : "#006A4E"}
                        stroke="#FAF8F4"
                        strokeWidth="2"
                      />
                    </g>
                  );
                })}
              </svg>
            </div>

            <ul className="mt-5 space-y-2">
              {current?.highlights.map((h) => (
                <li
                  key={h}
                  className="rounded-xl border border-[#ECE7DC] bg-[#FAF8F4] px-3.5 py-2.5 text-xs leading-relaxed text-slate-700"
                >
                  {h}
                </li>
              ))}
            </ul>
          </HoloTiltCard>
        </div>
      </div>
    </section>
  );
}
