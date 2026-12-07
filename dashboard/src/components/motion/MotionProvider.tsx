"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { MotionConfig } from "framer-motion";
import type { LangMode, MotionMode } from "@/types/observatory";

interface ObservatoryUIContextValue {
  motionMode: MotionMode;
  setMotionMode: (mode: MotionMode) => void;
  langMode: LangMode;
  setLangMode: (mode: LangMode) => void;
  toastMessage: string | null;
  showToast: (msg: string) => void;
}

const ObservatoryUIContext = createContext<ObservatoryUIContextValue | null>(null);

export function MotionProvider({ children }: { children: React.ReactNode }) {
  const [motionMode, setMotionMode] = useState<MotionMode>("full");
  const [langMode, setLangMode] = useState<LangMode>("en");
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (mq.matches) {
      setMotionMode("reduced");
    }
  }, []);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    window.setTimeout(() => {
      setToastMessage((prev) => (prev === msg ? null : prev));
    }, 2200);
  };

  return (
    <ObservatoryUIContext.Provider
      value={{ motionMode, setMotionMode, langMode, setLangMode, toastMessage, showToast }}
    >
      <MotionConfig reducedMotion={motionMode === "reduced" ? "always" : "never"}>
        {children}
      </MotionConfig>
    </ObservatoryUIContext.Provider>
  );
}

export function useObservatoryUI(): ObservatoryUIContextValue {
  const ctx = useContext(ObservatoryUIContext);
  if (!ctx) {
    throw new Error("useObservatoryUI must be used inside MotionProvider");
  }
  return ctx;
}
