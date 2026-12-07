"use client";

import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Globe2, Lock } from "lucide-react";

const LOCALES = [
  { code: "bn-BD", name: "Bangla (BD)", digits: "২৫০০ → 2500", prompt: "দয়া করে SKU-1001 অর্ডার ও TXN-9001 (২৫০০ টাকা) যাচাই করে 01000000901-এ স্ট্যাটাস জানান।" },
  { code: "bn-IN", name: "Bangla (WB)", digits: "২৫০০ → 2500", prompt: "অনুগ্রহ করে SKU-1001 ও TXN-9001 (২৫০০ টাকা) একটু দেখে 01000000901-এ বলুন।" },
  { code: "syl-BD", name: "Sylheti", digits: "২৫০০ → 2500", prompt: "ভাইসাব, SKU-1001 অর TXN-9001 (২৫০০ টাকা) একটু দেইখ্যা 01000000901-ও কইন যেন।" },
  { code: "ctg-BD", name: "Chittagonian", digits: "২৫০০ → 2500", prompt: "অ ভাই, SKU-1001 আর TXN-9001 (২৫০০ টাকা) গম গরি চাইয়্যে 01000000901-এ খবর দন।" },
  { code: "ccp-BD", name: "Chakma", digits: "২৫০০ → 2500", prompt: "দাদা, SKU-1001 আর TXN-9001 (২৫০০ টাকা) চেক গরি 01000000901-এ কইয়ো।" },
  { code: "as-IN", name: "Assamese", digits: "২৫০০ → 2500", prompt: "অনুগ্ৰহ কৰি SKU-1001 আৰু TXN-9001 (২৫০০) পৰীক্ষা কৰি 01000000901-ত স্থিতি জনাওক।" },
  { code: "hi-IN", name: "Hindi", digits: "२५०० → 2500", prompt: "कृपया SKU-1001 और TXN-9001 (२५००) की जाँच करके 01000000901 पर स्थिति बताइए।" },
  { code: "hi-Latn", name: "Hinglish", digits: "2500 → 2500", prompt: "Kripya SKU-1001 aur TXN-9001 (2500) check karke 01000000901 par status batayein." },
  { code: "ur-PK", name: "Urdu", digits: "۲۵۰۰ → 2500", prompt: "براہ کرم SKU-1001 اور TXN-9001 (۲۵۰۰) چیک کر کے 01000000901 پر تفصیل بتائیں۔" },
  { code: "ur-Latn", name: "Roman-Urdu", digits: "2500 → 2500", prompt: "Barah-e-karam SKU-1001 aur TXN-9001 (2500) check karke 01000000901 par batayein." },
] as const;

const PROTECTED_ENTITIES = ["SKU-1001", "TXN-9001", "01000000901"] as const;

export function SouthAsiaScriptSimulator() {
  const [selectedIdx, setSelectedIdx] = useState<number>(0);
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

      <div className="flex flex-wrap gap-1.5">
        {LOCALES.map((loc, idx) => (
          <button
            key={loc.code}
            type="button"
            onClick={() => setSelectedIdx(idx)}
            className={`rounded-full px-3 py-1.5 font-mono text-xs font-semibold transition ${
              idx === selectedIdx
                ? "bg-[#006A4E] text-white shadow-sm"
                : "border border-[#E5DFD3] bg-white text-[#4A5550] hover:border-[#006A4E]/40 hover:text-[#0F1E1A]"
            }`}
          >
            {loc.code} · {loc.name}
          </button>
        ))}
      </div>

      <div className="rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 font-mono font-bold text-[#006A4E]">
            <Globe2 className="h-3.5 w-3.5" /> {current.code} ({current.name})
          </span>
          <span className="rounded-md border border-[#006A4E]/25 bg-[#006A4E]/10 px-2.5 py-0.5 font-mono font-semibold text-[#006A4E]">
            Numeral Bridge: {current.digits}
          </span>
        </div>

        <AnimatePresence mode="wait">
          <motion.p
            key={current.code}
            initial={{ opacity: 0, y: 8, filter: "blur(4px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            exit={{ opacity: 0, y: -8, filter: "blur(4px)" }}
            transition={{ duration: 0.24 }}
            className="mt-4 rounded-xl border border-[#E5DFD3] bg-white p-4 font-bn text-lg font-medium leading-relaxed text-[#0F1E1A]"
          >
            {current.prompt}
          </motion.p>
        </AnimatePresence>

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#E5DFD3] pt-3">
          <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#C26D2D]">
            <Lock className="h-3.5 w-3.5" /> Protected Entity Tokens:
          </span>
          {PROTECTED_ENTITIES.map((tok) => (
            <span
              key={tok}
              className="rounded-full border border-[#C26D2D]/35 bg-[#C26D2D]/10 px-2.5 py-0.5 font-mono text-xs font-semibold text-[#9A521D]"
            >
              {tok}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
