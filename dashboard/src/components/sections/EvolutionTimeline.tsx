"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import type { ObservatoryPayload } from "@/types/observatory";

export function EvolutionTimeline({ data }: { data: ObservatoryPayload }) {
  const [activeIdx, setActiveIdx] = useState<number>(data.milestones.length - 1);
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
  const areaPath =
    points.length > 0
      ? `${linePath} L ${points[points.length - 1]!.x.toFixed(1)} ${chartH - padY} L ${points[0]!.x.toFixed(1)} ${chartH - padY} Z`
      : "";

  const current = milestones[activeIdx] ?? milestones[0];

  return (
    <section id="evolution" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="mb-8">
        <span className="font-mono text-xs uppercase tracking-widest text-emerald-400">
          v1.0 → v20.0 Longitudinal Growth
        </span>
        <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
          Evolution Rail &amp; Cumulative Scale
        </h2>
      </div>

      <div className="grid gap-8 lg:grid-cols-12">
        {/* Scrollable / Interactive Milestone Rail */}
        <div className="space-y-2.5 lg:col-span-6">
          {milestones.map((m, idx) => {
            const isSel = idx === activeIdx;
            return (
              <motion.button
                key={m.release}
                type="button"
                onClick={() => setActiveIdx(idx)}
                whileHover={{ x: 4 }}
                className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3 text-left transition ${
                  isSel
                    ? "border-emerald-400/60 bg-emerald-500/10 shadow-[0_0_24px_rgba(16,185,129,0.12)]"
                    : "border-slate-800/80 bg-slate-900/50 hover:border-slate-700"
                }`}
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-emerald-300">{m.release}</span>
                    <span className="font-display text-sm font-semibold text-slate-100">{m.codename}</span>
                  </div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-400">{m.conditions}</div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-sm font-bold text-slate-100">
                    {m.cumulative_tasks.toLocaleString()}
                  </div>
                  <div className="font-mono text-[10px] text-cyan-300">+{m.added_tasks} tasks</div>
                </div>
              </motion.button>
            );
          })}
        </div>

        {/* Synchronized Animated Cumulative Growth SVG Chart + Active Details */}
        <div className="lg:col-span-6">
          <div className="glass-card sticky top-20 rounded-3xl p-6">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-mono text-xs text-cyan-300">{current?.release}</div>
                <h3 className="font-display text-xl font-bold text-slate-50">{current?.codename}</h3>
              </div>
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 font-mono text-sm font-bold text-emerald-300">
                {current?.cumulative_tasks.toLocaleString()} tasks
              </div>
            </div>

            <div className="mt-5 overflow-hidden rounded-2xl border border-slate-800/80 bg-[#070B14] p-3">
              <svg viewBox={`0 0 ${chartW} ${chartH}`} className="h-[210px] w-full">
                <defs>
                  <linearGradient id="growthFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#10B981" stopOpacity="0.38" />
                    <stop offset="100%" stopColor="#06B6D4" stopOpacity="0.02" />
                  </linearGradient>
                </defs>
                <path d={areaPath} fill="url(#growthFill)" />
                <motion.path
                  d={linePath}
                  fill="none"
                  stroke="#10B981"
                  strokeWidth="2.5"
                  initial={{ pathLength: 0 }}
                  whileInView={{ pathLength: 1 }}
                  viewport={{ once: true, amount: 0.3 }}
                  transition={{ duration: 1.2, ease: "easeInOut" }}
                />
                {points.map((pt, idx) => {
                  const sel = idx === activeIdx;
                  return (
                    <g key={pt.m.release} onClick={() => setActiveIdx(idx)} className="cursor-pointer">
                      <circle
                        cx={pt.x}
                        cy={pt.y}
                        r={sel ? 6 : 3.5}
                        fill={sel ? "#F59E0B" : "#06B6D4"}
                        stroke="#05070D"
                        strokeWidth="1.5"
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
                  className="rounded-xl border border-slate-800/80 bg-slate-900/60 px-3.5 py-2.5 text-xs leading-relaxed text-slate-300"
                >
                  {h}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}
