"use client";

import React, { useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Search, Sparkles, Command, ShieldCheck, X } from "lucide-react";
import type { LangMode, MotionMode, ObservatoryPayload } from "@/types/observatory";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

export function TopBarAndPalette({
  data,
  onSelectCondition,
}: {
  data: ObservatoryPayload;
  onSelectCondition: (id: string) => void;
}) {
  const { motionMode, setMotionMode, langMode, setLangMode, toastMessage } = useObservatoryUI();
  const [open, setOpen] = useState<boolean>(false);
  const [query, setQuery] = useState<string>("");

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((prev) => !prev);
      } else if (e.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    const conds = data.conditions
      .filter((c) => !q || `${c.id} ${c.key} ${c.label_en} ${c.category}`.toLowerCase().includes(q))
      .slice(0, 6);
    const mans = data.manifests
      .filter((m) => !q || `${m.version} ${m.manifest_sha256}`.toLowerCase().includes(q))
      .slice(0, 5);
    return { conds, mans };
  }, [data.conditions, data.manifests, query]);

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#05070D]/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <a href="#top" className="flex items-center gap-2 font-display text-base font-bold tracking-tight text-slate-50">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-400 ring-1 ring-emerald-400/40">
                <Sparkles className="h-4 w-4" />
              </span>
              BanglaTau-2000
            </a>
            <span className="hidden items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300 md:inline-flex">
              <ShieldCheck className="h-3 w-3" /> v{data.version} · {data.commit_sha} · {data.summary.canonical_tasks.toLocaleString()} Tasks · Zero Fabricated Data
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Motion toggle */}
            <div className="hidden items-center rounded-full border border-slate-800 bg-slate-900/80 p-0.5 text-[11px] sm:flex">
              {(["full", "balanced", "reduced"] as const satisfies readonly MotionMode[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMotionMode(m)}
                  className={`rounded-full px-2.5 py-1 capitalize transition ${
                    motionMode === m ? "bg-slate-800 text-emerald-300" : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>

            {/* Language mode toggle */}
            <div className="flex items-center rounded-full border border-slate-800 bg-slate-900/80 p-0.5 text-[11px]">
              {(
                [
                  { id: "en", label: "EN" },
                  { id: "bn", label: "বাংলা" },
                  { id: "banglish", label: "Banglish" },
                ] as const satisfies ReadonlyArray<{ id: LangMode; label: string }>
              ).map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => setLangMode(l.id)}
                  className={`rounded-full px-2.5 py-1 transition ${
                    langMode === l.id ? "bg-cyan-500/20 text-cyan-200" : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>

            {/* Command Palette button */}
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-700/80 bg-slate-900/80 px-3 py-1.5 font-mono text-xs text-slate-300 transition hover:border-emerald-400/50 hover:text-emerald-200"
            >
              <Command className="h-3.5 w-3.5" />
              <span>⌘K</span>
            </button>
          </div>
        </div>
      </header>

      {/* Command Palette Modal */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 px-4 pt-20 backdrop-blur-md"
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: -12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: -12 }}
              onClick={(e) => e.stopPropagation()}
              className="w-full max-w-xl overflow-hidden rounded-2xl border border-slate-700/80 bg-[#0A101F] shadow-2xl"
            >
              <div className="flex items-center gap-3 border-b border-slate-800 px-4 py-3">
                <Search className="h-4 w-4 text-slate-400" />
                <input
                  autoFocus
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Jump to condition (C0–C23), manifest (v1.0–v20.0), or SHA-256..."
                  className="w-full bg-transparent text-sm text-slate-100 placeholder-slate-500 outline-none"
                />
                <button type="button" onClick={() => setOpen(false)} className="text-slate-400 hover:text-slate-200">
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="max-h-80 space-y-4 overflow-y-auto p-4">
                <div>
                  <div className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-slate-500">
                    Conditions (C0–C23)
                  </div>
                  <div className="space-y-1">
                    {results.conds.map((c) => (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => {
                          onSelectCondition(c.id);
                          setOpen(false);
                          document.getElementById("conditions")?.scrollIntoView({ behavior: "smooth" });
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-slate-200 hover:bg-emerald-500/15"
                      >
                        <span>
                          <strong className="font-mono text-emerald-300">{c.id}</strong> · {c.label_en}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">{c.linked_manifest}</span>
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-slate-500">
                    Frozen Manifests (27/27)
                  </div>
                  <div className="space-y-1">
                    {results.mans.map((m) => (
                      <a
                        key={m.version}
                        href="#vault"
                        onClick={() => setOpen(false)}
                        className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-xs text-slate-200 hover:bg-cyan-500/15"
                      >
                        <span className="font-mono text-cyan-300">{m.version}</span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {m.total_tasks} tasks · {m.manifest_sha256.slice(0, 18)}…
                        </span>
                      </a>
                    ))}
                  </div>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Spring Toast Notification */}
      <AnimatePresence>
        {toastMessage && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.95 }}
            className="fixed right-5 bottom-5 z-50 rounded-xl border border-emerald-400/50 bg-[#0B1424]/95 px-4 py-2.5 font-mono text-xs text-emerald-200 shadow-xl backdrop-blur-md"
          >
            {toastMessage}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
