"use client";

import React from "react";
import type { ObservatoryPayload } from "@/types/observatory";

export function TelemetryMarquee({ data }: { data: ObservatoryPayload }) {
  const topItems = [
    ...data.conditions.slice(0, 12).map((c) => ({
      id: `c-${c.id}`,
      badge: c.id,
      text: c.label_en,
      tone: "emerald" as const,
    })),
    ...data.domains.map((d) => ({
      id: `d-${d.id}`,
      badge: d.id.toUpperCase(),
      text: `${d.brand} · ${d.root_tasks} tasks`,
      tone: "terracotta" as const,
    })),
  ];

  const bottomItems = [
    ...data.conditions.slice(12).map((c) => ({
      id: `c-${c.id}`,
      badge: c.id,
      text: c.label_en,
      tone: "crimson" as const,
    })),
    ...data.manifests.slice(-10).map((m) => ({
      id: `m-${m.version}`,
      badge: m.version,
      text: `${m.manifest_sha256.slice(0, 18)}… (${m.total_tasks})`,
      tone: "emerald" as const,
    })),
  ];

  const renderChip = (
    item: { id: string; badge: string; text: string; tone: "emerald" | "crimson" | "terracotta" },
    dupKey: string,
  ) => {
    const badgeClass =
      item.tone === "crimson"
        ? "bg-[#D92B3A]/10 text-[#B91C2B] border-[#D92B3A]/25"
        : item.tone === "terracotta"
          ? "bg-[#C26D2D]/10 text-[#9A4E16] border-[#C26D2D]/25"
          : "bg-[#006A4E]/10 text-[#006A4E] border-[#006A4E]/25";
    return (
      <div
        key={`${dupKey}-${item.id}`}
        className="inline-flex shrink-0 items-center gap-2 rounded-full border border-[#E5DFD3] bg-white/95 px-3 py-1.5 shadow-2xs"
      >
        <span className={`rounded-full border px-2 py-0.5 font-mono text-[10px] font-bold ${badgeClass}`}>
          {item.badge}
        </span>
        <span className="font-mono text-[11px] font-medium text-[#0F1E1A]">{item.text}</span>
      </div>
    );
  };

  return (
    <div className="marquee-track relative overflow-hidden border-y border-[#E5DFD3] bg-[#F3EFE6]/65 py-3.5">
      {/* Subtle edge fades */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 z-10 w-16 bg-gradient-to-r from-[#FAF8F4] to-transparent"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 right-0 z-10 w-16 bg-gradient-to-l from-[#FAF8F4] to-transparent"
      />

      <div className="space-y-2.5">
        <div className="flex w-max gap-2.5 animate-marquee-left">
          {topItems.map((it) => renderChip(it, "a"))}
          {topItems.map((it) => renderChip(it, "b"))}
        </div>
        <div className="flex w-max gap-2.5 animate-marquee-right">
          {bottomItems.map((it) => renderChip(it, "a"))}
          {bottomItems.map((it) => renderChip(it, "b"))}
        </div>
      </div>
    </div>
  );
}
