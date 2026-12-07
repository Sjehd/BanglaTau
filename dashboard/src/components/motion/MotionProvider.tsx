"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { MotionConfig } from "framer-motion";
import type { LangMode, MotionMode } from "@/types/observatory";
import type { SparkBurstTrigger } from "@/types/motion";

interface ObservatoryUIContextValue {
  readonly motionMode: MotionMode;
  readonly setMotionMode: (mode: MotionMode) => void;
  readonly langMode: LangMode;
  readonly setLangMode: (mode: LangMode) => void;
  readonly toastMessage: string | null;
  readonly showToast: (msg: string) => void;
  readonly cinemaAutoPlay: boolean;
  readonly setCinemaAutoPlay: (enabled: boolean) => void;
  readonly toggleCinemaAutoPlay: () => void;
  readonly sparkQueue: readonly SparkBurstTrigger[];
  readonly emitSpark: (x: number, y: number) => void;
}

const ObservatoryUIContext = createContext<ObservatoryUIContextValue | null>(null);

export function MotionProvider({ children }: { children: React.ReactNode }) {
  const [motionMode, setMotionMode] = useState<MotionMode>("hyper");
  const [langMode, setLangMode] = useState<LangMode>("en");
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [cinemaAutoPlay, setCinemaAutoPlay] = useState<boolean>(false);
  const [sparkQueue, setSparkQueue] = useState<readonly SparkBurstTrigger[]>([]);
  const sparkCounter = useRef<number>(1);

  useEffect(() => {
    document.documentElement.dataset.motion = motionMode;
  }, [motionMode]);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (mq.matches) {
      setMotionMode("reduced");
    }
    const onChange = (e: MediaQueryListEvent) => {
      if (e.matches) {
        setMotionMode("reduced");
      }
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const showToast = useCallback((msg: string) => {
    setToastMessage(msg);
    window.setTimeout(() => {
      setToastMessage((prev) => (prev === msg ? null : prev));
    }, 2400);
  }, []);

  const toggleCinemaAutoPlay = useCallback(() => {
    setCinemaAutoPlay((prev) => !prev);
  }, []);

  const emitSpark = useCallback((x: number, y: number) => {
    const id = sparkCounter.current;
    sparkCounter.current += 1;
    setSparkQueue((prev) => [...prev.slice(-4), { id, x, y }]);
    window.setTimeout(() => {
      setSparkQueue((prev) => prev.filter((item) => item.id !== id));
    }, 900);
  }, []);

  return (
    <ObservatoryUIContext.Provider
      value={{
        motionMode,
        setMotionMode,
        langMode,
        setLangMode,
        toastMessage,
        showToast,
        cinemaAutoPlay,
        setCinemaAutoPlay,
        toggleCinemaAutoPlay,
        sparkQueue,
        emitSpark,
      }}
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
