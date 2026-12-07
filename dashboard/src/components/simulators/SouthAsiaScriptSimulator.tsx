"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Globe2, Lock, ArrowRight } from "lucide-react";
import { useObservatoryUI } from "@/components/motion/MotionProvider";
import { ScrambleText } from "@/components/motion/KineticText";

const LOCALES = [
  { code: "bn-BD", name: "Bangla (BD)", nativeDigits: "২৫০০", prompt: "দয়া করে SKU-1001 অর্ডার ও TXN-9001 (২৫০০ টাকা) যাচাই করে 01000000901-এ স্ট্যাটাস জানান।" },
  { code: "bn-IN", name: "Bangla (WB)", nativeDigits: "২৫০০", prompt: "অনুগ্রহ করে SKU-1001 ও TXN-9001 (২৫০০ টাকা) একটু দেখে 01000000901-এ বলুন।" },
  { code: "syl-BD", name: "Sylheti", nativeDigits: "২৫০০", prompt: "ভাইসাব, SKU-1001 অর TXN-9001 (২৫০০ টাকা) একটু দেইখ্যা 01000000901-ও কইন যেন।" },
  { code: "ctg-BD", name: "Chittagonian", nativeDigits: "২৫০০", prompt: "অ ভাই, SKU-1001 আর TXN-9001 (২৫০০ টাকা) গম গরি চাইয়্যে 01000000901-এ খবর দন।" },
  { code: "ccp-BD", name: "Chakma", nativeDigits: "২৫০০", prompt: "দাদা, SKU-1001 আর TXN-9001 (২৫০০ টাকা) চেক গরি 01000000901-এ কইয়ো।" },
  { code: "as-IN", name: "Assamese", nativeDigits: "২৫০০", prompt: "অনুগ্ৰহ কৰি SKU-1001 আৰু TXN-9001 (২৫০০) পৰীক্ষা কৰি 01000000901-ত স্থিতি জনাওক।" },
  { code: "hi-IN", name: "Hindi", nativeDigits: "२५००", prompt: "कृपया SKU-1001 और TXN-9001 (२५००) की जाँच करके 01000000901 पर स्थिति बताइए।" },
  { code: "hi-Latn", name: "Hinglish", nativeDigits: "2500", prompt: "Kripya SKU-1001 aur TXN-9001 (2500) check karke 01000000901 par status batayein." },
  { code: "ur-PK", name: "Urdu", nativeDigits: "۲۵۰۰", prompt: "براہ کرم SKU-1001 اور TXN-9001 (۲۵۰۰) چیک کر کے 01000000901 پر تفصیل بتائیں۔" },
  { code: "ur-Latn", name: "Roman-Urdu", nativeDigits: "2500", prompt: "Barah-e-karam SKU-1001 aur TXN-9001 (2500) check karke 01000000901 par batayein." },
] as const;

const PROTECTED_ENTITIES = ["SKU-1001", "TXN-9001", "01000000901"] as const;

export function SouthAsiaScriptSimulator() {
  const { cinemaAutoPlay } = useObservatoryUI();
  const [selectedIdx, setSelectedIdx] = useState<number>(0);

  useEffect(() => {
    if (!cinemaAutoPlay) return;
    const t = window.setInterval(() => {
      setSelectedIdx((i) => (i + 1) % LOCALES.length);
    }, 1500);
    return () => window.clearInterval(t);
  }, [cinemaAutoPlay]);

  const current = LOCALES[selectedIdx] ?? LOCALES[0];

  return (
    <div className="space-y-4">
      <div>
        <h4 className="font-display text-lg font-bold text-[#0F1E1A]">
          C21 · 10-Locale SouthAsia MSPI Script Morpher
        </h4>
        <p className="text-sm text-[#4A5550]">
          Isomorphic task evaluation across 10 scripts &amp; dialects with entity-ID protection and numeral bridging.
        </p>
      </div>

      {/* Magnetic 10-Locale Selector Ribbon */}
      <div className="flex flex-wrap gap-1.5">
        {LOCALES.map((loc, idx) => {
          const active = idx === selectedIdx;
          return (
            <button
              key={loc.code}
              type="button"
              onClick={() => setSelectedIdx(idx)}
              className={`relative rounded-full px-3 py-1.5 font-mono text-xs font-semibold transition ${
                active
                  ? "text-white"
                  : "border border-[#E5DFD3] bg-white text-[#4A5550] hover:border-[#006A4E]/40 hover:text-[#0F1E1A]"
              }`}
            >
              {active && (
                <motion.span
                  layoutId="southasia-locale-pill"
                  transition={{ type: "spring", stiffness: 380, damping: 28 }}
                  className="absolute inset-0 rounded-full bg-[#006A4E] shadow-sm"
                />
              )}
              <span className="relative z-10">
                {loc.code} · {loc.name}
              </span>
            </button>
          );
        })}
      </div>

      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 font-mono font-bold text-[#006A4E]">
            <Globe2 className="h-3.5 w-3.5" /> {current.code} ({current.name})
          </span>

          {/* Animated Numeral-Conversion Flow Badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-[#006A4E]/25 bg-white px-3 py-1 font-mono text-xs font-bold">
            <span className="text-[#D92B3A]">{current.nativeDigits}</span>
            <motion.span
              animate={{ x: [0, 4, 0] }}
              transition={{ duration: 1.2, repeat: Infinity }}
              className="text-[#C26D2D]"
            >
              <ArrowRight className="h-3.5 w-3.5" />
            </motion.span>
            <span className="text-[#006A4E]">2500</span>
          </div>
        </div>

        {/* Cryptographic ScrambleText Wave Morph */}
        <div className="mt-4 rounded-xl border border-[#E5DFD3] bg-white p-4 font-bn text-lg font-medium leading-relaxed text-[#0F1E1A]">
          <ScrambleText text={current.prompt} charset="bangla" scrambleOnHover={false} />
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#E5DFD3] pt-3">
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#C26D2D]">
            <Lock className="h-3.5 w-3.5" /> Protected Entity Tokens (Zero Drift):
          </span>
          {PROTECTED_ENTITIES.map((tok) => (
            <motion.span
              key={tok}
              animate={{ boxShadow: ["0 0 0px rgba(194,109,45,0)", "0 0 12px rgba(194,109,45,0.3)", "0 0 0px rgba(194,109,45,0)"] }}
              transition={{ duration: 2.2, repeat: Infinity }}
              className="rounded-full border border-[#C26D2D]/45 bg-[#C26D2D]/10 px-2.5 py-0.5 font-mono text-xs font-bold text-[#9A521D]"
            >
              {tok}
            </motion.span>
          ))}
        </div>
      </div>
    </div>
  );
}
