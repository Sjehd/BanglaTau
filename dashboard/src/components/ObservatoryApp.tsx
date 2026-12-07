"use client";

import React, { useState } from "react";
import type { ObservatoryPayload } from "@/types/observatory";
import { MotionProvider } from "@/components/motion/MotionProvider";
import { ScrollProgressRail } from "@/components/motion/MotionPrimitives";
import { TopBarAndPalette } from "@/components/sections/TopBarAndPalette";
import { HeroSection } from "@/components/sections/HeroSection";
import { EvolutionTimeline } from "@/components/sections/EvolutionTimeline";
import { ConditionMatrixSection } from "@/components/sections/ConditionMatrixSection";
import { ProtocolPlayground } from "@/components/simulators/ProtocolPlayground";
import { LeaderboardAndVaultSection } from "@/components/sections/LeaderboardAndVaultSection";

export function ObservatoryApp({ data }: { data: ObservatoryPayload }) {
  const [selectedConditionId, setSelectedConditionId] = useState<string | null>(null);

  return (
    <MotionProvider>
      <div className="min-h-screen bg-[#05070D] text-slate-50 selection:bg-emerald-500/30 selection:text-emerald-100">
        <ScrollProgressRail />
        <TopBarAndPalette data={data} onSelectCondition={(id) => setSelectedConditionId(id)} />
        <main>
          <HeroSection data={data} />
          <EvolutionTimeline data={data} />
          <ConditionMatrixSection
            data={data}
            selectedConditionId={selectedConditionId}
            onSelectCondition={setSelectedConditionId}
          />
          <ProtocolPlayground />
          <LeaderboardAndVaultSection data={data} />
        </main>
        <footer className="border-t border-slate-800/80 py-10 text-center text-xs text-slate-500">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <p className="font-mono">
              BanglaTau v{data.version} · Commit {data.commit_sha} · {data.summary.canonical_tasks.toLocaleString()} Canonical Tasks · Zero Fabricated Data
            </p>
            <p className="mt-1.5">
              100% synthetic domains (Shapla Pay, KenaBazaar, Kodom Bank PLC, Megh Telecom, DeshCourier, BidyutPay, NagorikSeba, ShasthoDesk &amp; ShikkhaHub) · MIT Code / CC BY 4.0 Data
            </p>
          </div>
        </footer>
      </div>
    </MotionProvider>
  );
}
