"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  motion,
  useInView,
  useMotionValue,
  useScroll,
  useSpring,
  useTransform,
} from "framer-motion";
import { useObservatoryUI } from "./MotionProvider";
import { isHighMotion } from "@/lib/motion-engine";

export function MagneticButton({
  children,
  onClick,
  className = "",
  type = "button",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  className?: string;
  type?: "button" | "submit" | "reset";
}) {
  const { motionMode } = useObservatoryUI();
  const ref = useRef<HTMLButtonElement | null>(null);
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const sx = useSpring(x, { stiffness: 320, damping: 20 });
  const sy = useSpring(y, { stiffness: 320, damping: 20 });

  const handleMove = (e: React.MouseEvent<HTMLButtonElement>) => {
    if (motionMode === "reduced" || !ref.current) return;
    const rect = ref.current.getBoundingClientRect();
    const dx = e.clientX - (rect.left + rect.width / 2);
    const dy = e.clientY - (rect.top + rect.height / 2);
    const factor = isHighMotion(motionMode) ? 0.18 : 0.08;
    x.set(dx * factor);
    y.set(dy * factor);
  };

  return (
    <motion.button
      ref={ref}
      type={type}
      style={{ x: sx, y: sy }}
      onMouseMove={handleMove}
      onMouseLeave={() => {
        x.set(0);
        y.set(0);
      }}
      whileTap={motionMode === "reduced" ? { scale: 1 } : { scale: 0.97 }}
      {...(onClick ? { onClick } : {})}
      className={className}
    >
      {children}
    </motion.button>
  );
}

export function TiltCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const { motionMode } = useObservatoryUI();
  const ref = useRef<HTMLDivElement | null>(null);
  const rx = useMotionValue(0);
  const ry = useMotionValue(0);
  const srx = useSpring(rx, { stiffness: 200, damping: 24 });
  const sry = useSpring(ry, { stiffness: 200, damping: 24 });

  const handleMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!isHighMotion(motionMode) || !ref.current) return;
    if (window.innerWidth < 768) return;
    const rect = ref.current.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    rx.set(-py * 9);
    ry.set(px * 9);
  };

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMove}
      onMouseLeave={() => {
        rx.set(0);
        ry.set(0);
      }}
      style={{
        rotateX: isHighMotion(motionMode) ? srx : 0,
        rotateY: isHighMotion(motionMode) ? sry : 0,
        transformPerspective: 900,
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function RollingCounter({
  value,
  prefix = "",
  suffix = "",
}: {
  value: number;
  prefix?: string;
  suffix?: string;
}) {
  const { motionMode } = useObservatoryUI();
  const ref = useRef<HTMLSpanElement | null>(null);
  const inView = useInView(ref, { once: true, amount: 0.3 });
  const [display, setDisplay] = useState<number>(motionMode === "reduced" ? value : 0);

  useEffect(() => {
    if (!inView) return;
    if (motionMode === "reduced") {
      setDisplay(value);
      return;
    }
    const start = performance.now();
    const duration = 1100;
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(Math.round(eased * value));
      if (p < 1) {
        raf = requestAnimationFrame(tick);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [inView, value, motionMode]);

  return (
    <span ref={ref} className="tabular-nums">
      {prefix}
      {display.toLocaleString("en-US")}
      {suffix}
    </span>
  );
}

export function ScrollProgressRail() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 180, damping: 28, restDelta: 0.001 });
  const opacity = useTransform(scrollYProgress, [0, 0.03], [0.25, 1]);

  return (
    <motion.div
      style={{ scaleX, opacity, transformOrigin: "0% 50%" }}
      className="fixed top-0 left-0 right-0 z-50 h-[3px] bg-gradient-to-r from-[#006A4E] via-[#D92B3A] to-[#C26D2D]"
    />
  );
}

interface NodePt {
  x: number;
  y: number;
  vx: number;
  vy: number;
  color: string;
  label: string;
}

const CONSTELLATION_LABELS: ReadonlyArray<{ label: string; color: string }> = [
  { label: "Shapla Pay", color: "#006A4E" },
  { label: "KenaBazaar", color: "#D92B3A" },
  { label: "Kodom Bank", color: "#006A4E" },
  { label: "Megh Telecom", color: "#C26D2D" },
  { label: "DeshCourier", color: "#006A4E" },
  { label: "BidyutPay", color: "#C26D2D" },
  { label: "NagorikSeba", color: "#006A4E" },
  { label: "ShasthoDesk", color: "#D92B3A" },
  { label: "A2A Dispute", color: "#D92B3A" },
  { label: "A2A Fraud", color: "#C26D2D" },
  { label: "A2A Logistics", color: "#006A4E" },
  { label: "A2A NOC", color: "#006A4E" },
];

export function ParticleConstellation() {
  const { motionMode } = useObservatoryUI();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let visible = true;
    const io = new IntersectionObserver(
      (entries) => {
        visible = Boolean(entries[0]?.isIntersecting);
      },
      { threshold: 0.05 },
    );
    io.observe(canvas);

    let tabVisible = document.visibilityState === "visible";
    const onVisibility = () => {
      tabVisible = document.visibilityState === "visible";
    };
    document.addEventListener("visibilitychange", onVisibility);

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let width = canvas.offsetWidth || 1200;
    let height = canvas.offsetHeight || 620;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const onResize = () => {
      width = canvas.offsetWidth || 1200;
      height = canvas.offsetHeight || 620;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    window.addEventListener("resize", onResize);

    const count = window.innerWidth < 768 ? 14 : motionMode === "hyper" ? 32 : motionMode === "full" ? 26 : 16;
    const nodes: NodePt[] = Array.from({ length: count }, (_, idx) => {
      const preset = CONSTELLATION_LABELS[idx % CONSTELLATION_LABELS.length];
      return {
        x: ((idx * 173) % Math.max(200, width - 80)) + 40,
        y: ((idx * 131) % Math.max(180, height - 80)) + 40,
        vx: ((idx % 2 === 0 ? 1 : -1) * (0.18 + (idx % 5) * 0.05)),
        vy: ((idx % 3 === 0 ? 1 : -1) * (0.14 + (idx % 4) * 0.05)),
        color: preset?.color ?? "#10B981",
        label: idx < CONSTELLATION_LABELS.length ? (preset?.label ?? "") : "",
      };
    });

    const mouse = { x: -9999, y: -9999 };
    const onMouse = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
    };
    window.addEventListener("mousemove", onMouse);

    let raf = 0;
    let frame = 0;

    const draw = () => {
      raf = requestAnimationFrame(draw);
      if (!visible || !tabVisible) return;
      frame += 1;
      ctx.clearRect(0, 0, width, height);

      for (const n of nodes) {
        if (motionMode !== "reduced") {
          const dx = n.x - mouse.x;
          const dy = n.y - mouse.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 130 && dist > 1) {
            n.x += (dx / dist) * 1.4;
            n.y += (dy / dist) * 1.4;
          }
          n.x += n.vx;
          n.y += n.vy;
          if (n.x < 16 || n.x > width - 16) n.vx *= -1;
          if (n.y < 16 || n.y > height - 16) n.vy *= -1;
        }
      }

      for (let i = 0; i < nodes.length; i += 1) {
        const a = nodes[i];
        if (!a) continue;
        for (let j = i + 1; j < nodes.length; j += 1) {
          const b = nodes[j];
          if (!b) continue;
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < 185) {
            const alpha = (1 - d / 185) * 0.22;
            ctx.strokeStyle = `rgba(0, 106, 78, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();

            if (isHighMotion(motionMode) && (i + j) % 7 === 0) {
              const t = ((frame * 0.012 + i * 0.17) % 1);
              const px = a.x + (b.x - a.x) * t;
              const py = a.y + (b.y - a.y) * t;
              ctx.fillStyle = "rgba(217, 43, 58, 0.75)";
              ctx.beginPath();
              ctx.arc(px, py, 2.2, 0, Math.PI * 2);
              ctx.fill();
            }
          }
        }
      }

      for (const n of nodes) {
        ctx.fillStyle = n.color;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.label ? 3.2 : 2, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    draw();
    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("mousemove", onMouse);
    };
  }, [motionMode]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full opacity-75"
    />
  );
}
