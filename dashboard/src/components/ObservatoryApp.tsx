"use client";

import React, { useState } from "react";
import type { ObservatoryPayload } from "@/types/observatory";
import { MotionProvider } from "@/components/motion/MotionProvider";
import { ScrollProgressRail } from "@/components/motion/MotionPrimitives";
import { JamdaniDivider, ShaplaCrest } from "@/components/motion/BanglaCulturalMotifs";
import { AuroraCyberBackdrop } from "@/components/motion/AuroraCyberBackdrop";
import { CursorAuraAndReticle } from "@/components/motion/CursorAuraAndReticle";
import { SparkBurstOverlay } from "@/components/motion/SparkBurstOverlay";
import { FloatingDock } from "@/components/motion/FloatingDock";
import { BootTelemetryVeil } from "@/components/motion/BootTelemetryVeil";
import { TelemetryMarquee } from "@/components/motion/TelemetryMarquee";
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
      <div className="relative min-h-screen bg-[#FAF8F4] pb-20 text-[#0F1E1A] selection:bg-[#006A4E]/15 selection:text-[#006A4E]">
        <BootTelemetryVeil
          manifestsCount={data.summary.manifests_count}
          tasksCount={data.summary.canonical_tasks}
        />
        <AuroraCyberBackdrop />
        <CursorAuraAndReticle />
        <SparkBurstOverlay />
        <ScrollProgressRail />

        <div className="relative z-10">
          <TopBarAndPalette data={data} onSelectCondition={(id) => setSelectedConditionId(id)} />
          <main>
            <HeroSection data={data} />
            <TelemetryMarquee data={data} />
            <JamdaniDivider label="v1.0 → v21.0 · বিবর্তন যাত্রা" />
            <EvolutionTimeline data={data} />
            <JamdaniDivider label="২৫টি মূল্যায়ন শর্ত ও ৯টি ডোমেইন" />
            <ConditionMatrixSection
              data={data}
              selectedConditionId={selectedConditionId}
              onSelectCondition={setSelectedConditionId}
            />
            <JamdaniDivider label="ইন্টারেক্টিভ প্রোটোকল প্লেগ্রাউন্ড" />
            <ProtocolPlayground />
            <JamdaniDivider label="ফেডারেটেড লিডারবোর্ড ও SHA-256 ভল্ট" />
            <LeaderboardAndVaultSection data={data} />
          </main>
          <footer className="border-t border-[#E5DFD3] bg-white/85 py-10 text-center text-xs text-slate-600">
            <div className="mx-auto flex max-w-7xl flex-col items-center gap-2 px-4 sm:px-6 lg:px-8">
              <ShaplaCrest className="h-8 w-8" />
              <p className="font-mono font-medium text-[#006A4E]">
                BanglaTau v{data.version} · Commit {data.commit_sha} · {data.summary.canonical_tasks.toLocaleString()} Canonical Tasks · Zero Fabricated Data
              </p>
              <p className="font-bn text-slate-600">
                ঢাকা, বাংলাদেশ থেকে তৈরি 🇧🇩 · ১০০% সিন্থেটিক ডোমেইন (Shapla Pay, KenaBazaar, Kodom Bank PLC, Megh Telecom, DeshCourier, BidyutPay, NagorikSeba, ShasthoDesk &amp; ShikkhaHub, KrishiLoan) · MIT Code / CC BY 4.0 Data
              </p>
            </div>
          </footer>
        </div>

        <FloatingDock />
      </div>
    </MotionProvider>
  );
}
