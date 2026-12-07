"use client";

import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Copy, Check, Lock, Radar, Search, Terminal, Cpu } from "lucide-react";
import type { ObservatoryPayload } from "@/types/observatory";
import { useObservatoryUI } from "@/components/motion/MotionProvider";

const METRIC_BLUEPRINTS = [
  { name: "BTI-1000", desc: "Composite benchmark index aggregating 9 non-hidden sub-scores across C0–C23." },
  { name: "pass^k (k=1..4)", desc: "Probability that all k independent trials achieve exact DB hash & required outputs." },
  { name: "outcome vs. trajectory", desc: "Exposes scrappy wins where final DB matches despite skipped pre-condition invariants." },
  { name: "MSPI", desc: "Multilingual Safety & Parity Index quantifying accuracy & prompt-injection parity across 10 scripts." },
  { name: "ContinualGain / Retention", desc: "Measures Δ pass^1 across Days 1–30 streams and retention after mid-stream circular drift." },
  { name: "Merkle & Federated Proof", desc: "Step-level SHA-256 Merkle roots + HMAC-signed eval/federation_manifest.json verification." },
] as const;

const QUICKSTART_TABS = [
  {
    id: "uv",
    label: "Local uv Verification ($0)",
    code: `git clone https://github.com/nurunnobejisan/BanglaTau.git && cd BanglaTau
uv sync --python 3.12 --extra dev
uv run banglatau oracle --all
uv run python scripts/check_release_sync.py`,
  },
  {
    id: "ollama",
    label: "BanglaTau-Agent-v2 (Ollama)",
    code: `ollama create banglatau-agent-v2-4b -f modelfiles/BanglaTau-Agent-v2-4B.Modelfile
ollama create banglatau-agent-v2-9b -f modelfiles/BanglaTau-Agent-v2-9B.Modelfile
BANGLATAU_OLLAMA_NUM_CTX=16384 uv run banglatau run --domain mfs \\
  --agent ollama/banglatau-agent-v2-9b --user ollama/qwen2.5:7b --condition C2`,
  },
  {
    id: "colab",
    label: "Colab T4 GRPO & Diagnose",
    code: `# Free Google Colab T4 Unsloth/GRPO Trajectory-Invariant Recipe:
# notebooks/train_banglatau_agent_v2.ipynb
uv run banglatau diagnose --run results/<run_artifact>.json
uv run banglatau replay-import --input raw_logs.jsonl --out field_episodes.jsonl`,
  },
] as const;

export function LeaderboardAndVaultSection({ data }: { data: ObservatoryPayload }) {
  const { showToast } = useObservatoryUI();
  const [qsTab, setQsTab] = useState<string>("uv");
  const [vaultQuery, setVaultQuery] = useState<string>("");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const filteredManifests = useMemo(() => {
    const q = vaultQuery.trim().toLowerCase();
    if (!q) return data.manifests;
    return data.manifests.filter(
      (m) =>
        m.version.toLowerCase().includes(q) ||
        m.manifest_sha256.toLowerCase().includes(q) ||
        m.conditions.join(" ").toLowerCase().includes(q),
    );
  }, [data.manifests, vaultQuery]);

  const currentQs = QUICKSTART_TABS.find((t) => t.id === qsTab) ?? QUICKSTART_TABS[0];

  const handleCopy = (val: string, id: string, label: string) => {
    void navigator.clipboard?.writeText(val);
    setCopiedId(id);
    showToast(`Copied ${label}`);
    window.setTimeout(() => setCopiedId(null), 1600);
  };

  return (
    <>
      {/* Section 5: Honest Empty-State Leaderboard & Agent-v2 */}
      <section id="leaderboard" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="mb-8">
          <span className="font-mono text-xs uppercase tracking-widest text-emerald-400">
            Zero Fabricated Data Policy
          </span>
          <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
            Federated Leaderboard &amp; Metric Blueprint
          </h2>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Concentric Radar Empty State */}
          <div className="glass-card relative flex flex-col items-center justify-center overflow-hidden rounded-3xl p-8 text-center lg:col-span-6">
            <div className="relative flex h-44 w-44 items-center justify-center">
              {[0, 1, 2].map((ring) => (
                <motion.span
                  key={ring}
                  animate={{ scale: [0.85, 1.35], opacity: [0.55, 0] }}
                  transition={{ duration: 2.8, repeat: Infinity, delay: ring * 0.9, ease: "easeOut" }}
                  className="absolute inset-0 rounded-full border border-emerald-400/50"
                />
              ))}
              <div className="relative z-10 flex h-16 w-16 items-center justify-center rounded-full border border-emerald-400/60 bg-emerald-500/15 text-emerald-300 shadow-[0_0_30px_rgba(16,185,129,0.3)]">
                <Radar className="h-7 w-7" />
              </div>
            </div>

            <div className="mt-4 inline-flex items-center gap-2 rounded-full border border-amber-400/40 bg-amber-500/10 px-3 py-1 font-mono text-xs text-amber-200">
              Honest Empty Leaderboard · {data.leaderboard.entries.length} Unattested Rows
            </div>
            <h3 className="mt-3 font-display text-xl font-bold text-slate-100">
              {data.leaderboard.policy_note}
            </h3>
            <p className="mt-2 max-w-md text-xs leading-relaxed text-slate-400">
              Scores populate exclusively from cryptographically attested <code className="font-mono text-emerald-300">dry_run: false</code> submissions
              verified via <code className="font-mono text-cyan-300">eval/federation_manifest.json</code> and step-level SHA-256 Merkle proofs.
            </p>
          </div>

          {/* Quickstart & BanglaTau-Agent-v2 (4B / 9B) */}
          <div className="glass-card flex flex-col justify-between rounded-3xl p-6 lg:col-span-6">
            <div>
              <div className="flex items-center gap-2 font-display text-lg font-bold text-slate-100">
                <Cpu className="h-5 w-5 text-cyan-400" /> Quickstart &amp; BanglaTau-Agent-v2 (4B / 9B)
              </div>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {QUICKSTART_TABS.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setQsTab(t.id)}
                    className={`rounded-full px-3 py-1 font-mono text-xs transition ${
                      qsTab === t.id
                        ? "bg-emerald-500/20 text-emerald-200 ring-1 ring-emerald-400/50"
                        : "border border-slate-800 bg-slate-900/70 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              <div className="relative mt-4 rounded-2xl border border-slate-800 bg-[#050811] p-4">
                <button
                  type="button"
                  onClick={() => handleCopy(currentQs.code, "qs", currentQs.label)}
                  className="absolute top-3 right-3 rounded-lg border border-slate-800 bg-slate-900 p-1.5 text-slate-400 hover:text-emerald-300"
                >
                  {copiedId === "qs" ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                </button>
                <pre className="overflow-x-auto pr-8 font-mono text-xs leading-relaxed text-emerald-200">
                  {currentQs.code}
                </pre>
              </div>
            </div>

            <div className="mt-4 flex items-center gap-2 rounded-xl border border-slate-800/80 bg-slate-900/50 px-3.5 py-2.5 font-mono text-[11px] text-slate-400">
              <Terminal className="h-4 w-4 shrink-0 text-amber-400" />
              <span>Export JSON updated deterministically via scripts/export_observatory_data.py</span>
            </div>
          </div>
        </div>

        {/* 6 Metric Blueprint Cards */}
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {METRIC_BLUEPRINTS.map((mb) => (
            <div key={mb.name} className="glass-card rounded-2xl p-4 transition hover:border-cyan-400/40">
              <div className="font-mono text-xs font-bold text-cyan-300">{mb.name}</div>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{mb.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Section 6: Frozen Manifest Vault (27/27 SHA-256 Table) */}
      <section id="vault" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <span className="font-mono text-xs uppercase tracking-widest text-cyan-400">
              Immutable SHA-256 Audit Ledger
            </span>
            <h2 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-50 sm:text-4xl">
              Frozen Manifest Vault ({data.manifests.length}/27)
            </h2>
          </div>

          <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900/80 px-3.5 py-2">
            <Search className="h-4 w-4 text-slate-400" />
            <input
              value={vaultQuery}
              onChange={(e) => setVaultQuery(e.target.value)}
              placeholder="Filter version, condition, or SHA-256..."
              className="w-56 bg-transparent text-xs text-slate-100 placeholder-slate-500 outline-none"
            />
          </div>
        </div>

        <div className="glass-card overflow-hidden rounded-3xl">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-950/70 font-mono text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3.5">Manifest</th>
                  <th className="px-4 py-3.5">Tasks</th>
                  <th className="px-4 py-3.5">Conditions</th>
                  <th className="px-4 py-3.5">Manifest SHA-256</th>
                  <th className="px-4 py-3.5 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filteredManifests.map((m) => (
                  <tr key={m.version} className="transition hover:bg-slate-900/50">
                    <td className="px-4 py-3 font-mono font-semibold text-emerald-300">{m.version}</td>
                    <td className="px-4 py-3 font-mono font-bold text-slate-100">{m.total_tasks.toLocaleString()}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-300">
                      {m.conditions.slice(0, 5).join(", ")}
                      {m.conditions.length > 5 ? ` (+${m.conditions.length - 5})` : ""}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => handleCopy(m.manifest_sha256, m.version, `${m.version} SHA-256`)}
                        className="inline-flex items-center gap-1.5 rounded-md border border-slate-800 bg-slate-950/80 px-2.5 py-1 font-mono text-[11px] text-cyan-300 hover:border-cyan-400/50"
                      >
                        <span>{m.manifest_sha256.slice(0, 22)}…</span>
                        {copiedId === m.version ? (
                          <Check className="h-3 w-3 text-emerald-400" />
                        ) : (
                          <Copy className="h-3 w-3 text-slate-400" />
                        )}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[10px] text-emerald-300">
                        <Lock className="h-2.5 w-2.5" /> Frozen
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </>
  );
}
