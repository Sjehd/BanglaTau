"use client";

import React, { useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Copy, Check, X, Layers, Terminal, Database } from "lucide-react";
import type { ConditionSpec, ObservatoryPayload } from "@/types/observatory";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const CATEGORIES = [
  "All",
  "Language & Register",
  "Multimodal & Web",
  "OS & Enterprise",
  "Multi-Agent & Security",
  "Causal & Field",
  "Federated",
] as const;

export function ConditionMatrixSection({
  data,
  selectedConditionId,
  onSelectCondition,
}: {
  data: ObservatoryPayload;
  selectedConditionId: string | null;
  onSelectCondition: (id: string | null) => void;
}) {
  const { langMode, showToast } = useObservatoryUI();
  const [category, setCategory] = useState<string>("All");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const filtered = useMemo(() => {
    if (category === "All") return data.conditions;
    return data.conditions.filter((c) => c.category === category);
  }, [data.conditions, category]);

  const activeCondition: ConditionSpec | null = useMemo(() => {
    if (!selectedConditionId) return null;
    return data.conditions.find((c) => c.id === selectedConditionId) ?? null;
  }, [data.conditions, selectedConditionId]);

  const activeManifest = useMemo(() => {
    if (!activeCondition) return null;
    return data.manifests.find((m) => m.version === activeCondition.linked_manifest) ?? null;
  }, [data.manifests, activeCondition]);

  const copyText = (text: string, key: string, label: string) => {
    void navigator.clipboard?.writeText(text);
    setCopiedKey(key);
    showToast(`Copied ${label}`);
    window.setTimeout(() => setCopiedKey(null), 1600);
  };

  return (
    <section id="conditions" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="font-mono text-xs uppercase tracking-widest text-amber-400">
            24 Conditions · 8 Domains + Cross-Domain
          </span>
          <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
            Condition Matrix (C0–C23) &amp; Domain Explorer
          </h2>
        </div>
      </div>

      {/* Category Filter Pills */}
      <div className="mb-6 flex flex-wrap gap-2">
        {CATEGORIES.map((cat) => {
          const isCur = cat === category;
          return (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`relative rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                isCur ? "text-slate-50" : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {isCur && (
                <motion.span
                  layoutId="condition-cat-pill"
                  transition={{ type: "spring", stiffness: 360, damping: 28 }}
                  className="absolute inset-0 rounded-full border border-cyan-400/50 bg-cyan-500/15"
                />
              )}
              <span className="relative z-10">{cat}</span>
            </button>
          );
        })}
      </div>

      {/* Bento Grid */}
      <motion.div layout className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <AnimatePresence mode="popLayout">
          {filtered.map((cond) => (
            <motion.button
              key={cond.id}
              layout
              type="button"
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.94 }}
              transition={{ duration: 0.2 }}
              onClick={() => onSelectCondition(cond.id)}
              className="glass-card group relative overflow-hidden rounded-2xl p-4 text-left transition hover:border-emerald-400/50 hover:shadow-[0_0_24px_rgba(16,185,129,0.12)]"
            >
              <div className="flex items-center justify-between">
                <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-xs font-bold text-emerald-300">
                  {cond.id}
                </span>
                <span className="font-mono text-[10px] text-slate-500">{cond.linked_manifest}</span>
              </div>
              <div className="mt-2.5 font-bn text-sm font-semibold text-slate-100 group-hover:text-emerald-200">
                {langMode === "bn" ? cond.label_bn : cond.label_en}
              </div>
              <div className="mt-2 flex items-center justify-between font-mono text-[10px] text-slate-400">
                <span>{cond.category}</span>
                <span className="text-cyan-300">{cond.linked_tasks} tasks</span>
              </div>
            </motion.button>
          ))}
        </AnimatePresence>
      </motion.div>

      {/* 8 Synthetic Domains + cross_domain */}
      <div className="mt-12">
        <h3 className="mb-4 inline-flex items-center gap-2 font-display text-xl font-bold text-slate-100">
          <Database className="h-5 w-5 text-emerald-400" /> Synthetic Domains ({data.summary.root_domain_tasks} Root Tasks · {data.summary.kb_circulars_count} KB Circulars)
        </h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.domains.map((dom) => (
            <div key={dom.id} className="glass-card rounded-2xl p-4">
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-mono text-xs text-cyan-300">{dom.id}</span>
                  <h4 className="font-display text-base font-semibold text-slate-100">{dom.brand}</h4>
                </div>
                <span className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-emerald-300">
                  {dom.root_tasks} tasks
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-400">{dom.summary}</p>
              <div className="mt-3 flex flex-wrap gap-1.5 font-mono text-[10px] text-slate-300">
                <span className="rounded bg-slate-900 px-2 py-0.5">easy {dom.easy}</span>
                <span className="rounded bg-slate-900 px-2 py-0.5">hard {dom.hard}</span>
                <span className="rounded bg-slate-900 px-2 py-0.5">refusal {dom.refusal}</span>
                <span className="rounded bg-slate-900 px-2 py-0.5 text-amber-300">{dom.kb_circulars} circulars</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Slide-Over Condition Inspector Drawer */}
      <AnimatePresence>
        {activeCondition && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => onSelectCondition(null)}
            className="fixed inset-0 z-50 flex justify-end bg-black/65 backdrop-blur-sm"
          >
            <motion.aside
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              onClick={(e) => e.stopPropagation()}
              className="flex h-full w-full max-w-md flex-col border-l border-slate-800 bg-[#080E1A] p-6 shadow-2xl"
            >
              <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-emerald-400" />
                  <span className="font-mono text-sm font-bold text-emerald-300">{activeCondition.id}</span>
                  <span className="font-mono text-xs text-slate-400">({activeCondition.key})</span>
                </div>
                <button
                  type="button"
                  onClick={() => onSelectCondition(null)}
                  className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="mt-5 flex-1 space-y-5 overflow-y-auto">
                <div>
                  <h4 className="font-display text-lg font-bold text-slate-100">{activeCondition.label_en}</h4>
                  <p className="mt-1 font-bn text-sm text-cyan-200">{activeCondition.label_bn}</p>
                </div>

                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
                    <div className="text-[10px] uppercase text-slate-500">Category</div>
                    <div className="mt-1 font-medium text-slate-200">{activeCondition.category}</div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
                    <div className="text-[10px] uppercase text-slate-500">Surface Mode</div>
                    <div className="mt-1 font-mono text-emerald-300">{activeCondition.surface_mode}</div>
                  </div>
                </div>

                {activeManifest && (
                  <div className="space-y-2 rounded-2xl border border-slate-800 bg-slate-900/50 p-4">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono font-semibold text-cyan-300">{activeManifest.path}</span>
                      <span className="font-mono text-slate-400">{activeManifest.total_tasks} tasks</span>
                    </div>
                    <div className="flex items-center justify-between gap-2 rounded-lg bg-slate-950 px-3 py-2 font-mono text-[11px] text-slate-300">
                      <span className="truncate">{activeManifest.manifest_sha256}</span>
                      <button
                        type="button"
                        onClick={() => copyText(activeManifest.manifest_sha256, "sha", "Manifest SHA-256")}
                        className="shrink-0 text-emerald-400 hover:text-emerald-300"
                      >
                        {copiedKey === "sha" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                      </button>
                    </div>
                  </div>
                )}

                <div className="space-y-2">
                  <div className="inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-slate-400">
                    <Terminal className="h-3.5 w-3.5 text-amber-400" /> Reproduce Locally ($0)
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-3 font-mono text-xs text-emerald-200">
                    <code className="break-all">{activeCondition.cli_command}</code>
                    <button
                      type="button"
                      onClick={() => copyText(activeCondition.cli_command, "cli", "CLI Command")}
                      className="shrink-0 text-slate-400 hover:text-emerald-300"
                    >
                      {copiedKey === "cli" ? <Check className="h-4 w-4 text-emerald-400" /> : <Copy className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              </div>
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
