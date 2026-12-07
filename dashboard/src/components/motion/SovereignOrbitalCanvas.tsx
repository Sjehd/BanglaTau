"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Globe2, Sparkles } from "lucide-react";
import { useObservatoryUI } from "./MotionProvider";
import type { OrbitalArc, OrbitalNode } from "@/types/motion";
import { mulberry32, project3D, quadBezierPoint, rotateX, rotateY } from "@/lib/motion-engine";

const DOMAIN_DEFS: ReadonlyArray<{ id: string; label: string; subtitle: string; color: string }> = [
  { id: "mfs", label: "Shapla Pay", subtitle: "MFS · 50 root tasks", color: "#006A4E" },
  { id: "ecommerce", label: "KenaBazaar", subtitle: "E-Commerce · 50 root tasks", color: "#D92B3A" },
  { id: "banking", label: "Kodom Bank", subtitle: "Banking · 50 root tasks", color: "#006A4E" },
  { id: "telecom", label: "Megh Telecom", subtitle: "Telecom · 50 root tasks", color: "#C26D2D" },
  { id: "logistics", label: "DeshCourier", subtitle: "Logistics · 50 root tasks", color: "#059669" },
  { id: "utilities", label: "BidyutPay", subtitle: "Utilities · 50 root tasks", color: "#C26D2D" },
  { id: "gov_services", label: "NagorikSeba", subtitle: "Gov Services · 50 root tasks", color: "#006A4E" },
  { id: "health_ed", label: "ShasthoDesk", subtitle: "Health & Ed · 50 root tasks", color: "#D92B3A" },
  { id: "agrifin", label: "KrishiLoan", subtitle: "AgriFin · 800 C24 tasks", color: "#006A4E" },
];

const LOCALE_DEFS: ReadonlyArray<{ id: string; label: string; subtitle: string; color: string }> = [
  { id: "bn-BD", label: "bn-BD", subtitle: "Bangla (Dhaka)", color: "#006A4E" },
  { id: "bn-IN", label: "bn-IN", subtitle: "Bangla (West Bengal)", color: "#059669" },
  { id: "syl-BD", label: "syl-BD", subtitle: "Sylheti Dialect", color: "#006A4E" },
  { id: "ctg-BD", label: "ctg-BD", subtitle: "Chittagonian Dialect", color: "#D92B3A" },
  { id: "ccp-BD", label: "ccp-BD", subtitle: "Chakma", color: "#C26D2D" },
  { id: "as-IN", label: "as-IN", subtitle: "Assamese", color: "#059669" },
  { id: "hi-IN", label: "hi-IN", subtitle: "Hindi (Devanagari)", color: "#C26D2D" },
  { id: "hi-Latn", label: "hi-Latn", subtitle: "Hinglish", color: "#4B5D57" },
  { id: "ur-PK", label: "ur-PK", subtitle: "Urdu (Nastaliq)", color: "#D92B3A" },
  { id: "ur-Latn", label: "ur-Latn", subtitle: "Roman-Urdu", color: "#4B5D57" },
];

function buildOrbitalGraph(): { nodes: readonly OrbitalNode[]; arcs: readonly OrbitalArc[] } {
  const allDefs = [
    ...DOMAIN_DEFS.map((d) => ({ ...d, kind: "domain" as const })),
    ...LOCALE_DEFS.map((l) => ({ ...l, kind: "locale" as const })),
  ];
  const radius = 128;
  const total = allDefs.length;
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));

  const nodes: OrbitalNode[] = allDefs.map((def, i) => {
    const y = 1 - (i / Math.max(1, total - 1)) * 2;
    const ringRadius = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = goldenAngle * i;
    return {
      id: def.id,
      label: def.label,
      subtitle: def.subtitle,
      kind: def.kind,
      color: def.color,
      pos: {
        x: Math.cos(theta) * ringRadius * radius,
        y: y * radius,
        z: Math.sin(theta) * ringRadius * radius,
      },
    };
  });

  const rng = mulberry32(20262000);
  const arcs: OrbitalArc[] = [];
  for (let i = 0; i < DOMAIN_DEFS.length; i += 1) {
    const targetLocaleA = DOMAIN_DEFS.length + (i % LOCALE_DEFS.length);
    const targetLocaleB = DOMAIN_DEFS.length + ((i + 3) % LOCALE_DEFS.length);
    arcs.push({
      id: `arc-${i}-a`,
      fromIndex: i,
      toIndex: targetLocaleA,
      color: i % 2 === 0 ? "#006A4E" : "#C26D2D",
      speed: 0.005 + rng() * 0.005,
      phase: rng(),
    });
    arcs.push({
      id: `arc-${i}-b`,
      fromIndex: i,
      toIndex: targetLocaleB,
      color: i % 3 === 0 ? "#D92B3A" : "#059669",
      speed: 0.004 + rng() * 0.005,
      phase: rng(),
    });
  }

  return { nodes, arcs };
}

export function SovereignOrbitalCanvas() {
  const { motionMode } = useObservatoryUI();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const { nodes, arcs } = useMemo(() => buildOrbitalGraph(), []);
  const [hoveredNode, setHoveredNode] = useState<OrbitalNode | null>(null);
  const hoveredIdRef = useRef<string | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let inView = true;
    let tabVisible = document.visibilityState === "visible";

    const io = new IntersectionObserver(
      (entries) => {
        inView = Boolean(entries[0]?.isIntersecting);
      },
      { threshold: 0.05 },
    );
    io.observe(canvas);

    const onVisibility = () => {
      tabVisible = document.visibilityState === "visible";
    };
    document.addEventListener("visibilitychange", onVisibility);

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let width = canvas.offsetWidth || 420;
    let height = canvas.offsetHeight || 340;

    const resize = () => {
      width = canvas.offsetWidth || 420;
      height = canvas.offsetHeight || 340;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener("resize", resize);

    let rotX = 0.28;
    let rotY = 0.4;
    let velX = 0;
    let velY = motionMode === "reduced" ? 0 : 0.0045;
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    let pointerX = -9999;
    let pointerY = -9999;

    const onPointerDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      canvas.setPointerCapture(e.pointerId);
    };

    const onPointerMove = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      pointerX = e.clientX - rect.left;
      pointerY = e.clientY - rect.top;
      if (dragging) {
        const dx = e.clientX - lastX;
        const dy = e.clientY - lastY;
        lastX = e.clientX;
        lastY = e.clientY;
        velY = dx * 0.0045;
        velX = dy * 0.0045;
        rotY += velY;
        rotX += velX;
      }
    };

    const onPointerUp = (e: PointerEvent) => {
      if (dragging) {
        dragging = false;
        if (canvas.hasPointerCapture(e.pointerId)) {
          canvas.releasePointerCapture(e.pointerId);
        }
      }
    };

    const onPointerLeave = () => {
      pointerX = -9999;
      pointerY = -9999;
      if (hoveredIdRef.current !== null) {
        hoveredIdRef.current = null;
        setHoveredNode(null);
      }
    };

    canvas.addEventListener("pointerdown", onPointerDown);
    canvas.addEventListener("pointermove", onPointerMove);
    canvas.addEventListener("pointerup", onPointerUp);
    canvas.addEventListener("pointerleave", onPointerLeave);

    let raf = 0;
    let frame = 0;

    const draw = () => {
      raf = requestAnimationFrame(draw);
      if (!inView || !tabVisible) return;

      frame += 1;
      if (!dragging && motionMode !== "reduced") {
        const targetSpin = motionMode === "hyper" ? 0.0048 : 0.003;
        velY = velY * 0.96 + targetSpin * 0.04;
        velX *= 0.94;
        rotY += velY;
        rotX += velX;
      }

      ctx.clearRect(0, 0, width, height);
      const cx = width / 2;
      const cy = height / 2;
      const minDim = Math.min(width, height);
      const focal = minDim * 0.88;
      const camZ = 380;
      const ringScale = Math.min(1, minDim / 300);

      // Subtle latitude / longitude wireframe rings
      ctx.save();
      ctx.strokeStyle = "rgba(0, 106, 78, 0.11)";
      ctx.lineWidth = 1;
      for (const ringR of [78, 118, 134]) {
        const sr = ringR * ringScale;
        ctx.beginPath();
        ctx.ellipse(cx, cy, sr, sr * 0.38, rotY * 0.35, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(cx, cy, 132 * ringScale, 0, Math.PI * 2);
      ctx.strokeStyle = "rgba(194, 109, 45, 0.16)";
      ctx.setLineDash([4, 6]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();

      const projected = nodes.map((node) => {
        const rx = rotateX(node.pos, rotX);
        const rxy = rotateY(rx, rotY);
        return {
          node,
          pt: project3D(rxy, cx, cy, focal, camZ),
        };
      });

      // Hit-test hovered node
      let nearest: OrbitalNode | null = null;
      let bestDist = 20;
      for (const item of projected) {
        const d = Math.hypot(item.pt.x - pointerX, item.pt.y - pointerY);
        if (d < bestDist) {
          bestDist = d;
          nearest = item.node;
        }
      }
      const nextId = nearest ? nearest.id : null;
      if (nextId !== hoveredIdRef.current) {
        hoveredIdRef.current = nextId;
        setHoveredNode(nearest);
      }

      // Draw curved quadratic Bezier arcs + data-packet comets
      for (const arc of arcs) {
        const a = projected[arc.fromIndex];
        const b = projected[arc.toIndex];
        if (!a || !b) continue;
        const isHighlighted =
          hoveredIdRef.current !== null &&
          (a.node.id === hoveredIdRef.current || b.node.id === hoveredIdRef.current);

        const midX = (a.pt.x + b.pt.x) / 2;
        const midY = (a.pt.y + b.pt.y) / 2;
        const pullX = midX + (cx - midX) * 0.22;
        const pullY = midY + (cy - midY) * 0.22 - 18;

        const baseAlpha = Math.min(a.pt.depthAlpha, b.pt.depthAlpha) * (isHighlighted ? 0.8 : 0.24);
        ctx.strokeStyle = isHighlighted ? "#D92B3A" : `rgba(0, 106, 78, ${baseAlpha.toFixed(3)})`;
        ctx.lineWidth = isHighlighted ? 1.8 : 1;
        ctx.beginPath();
        ctx.moveTo(a.pt.x, a.pt.y);
        ctx.quadraticCurveTo(pullX, pullY, b.pt.x, b.pt.y);
        ctx.stroke();

        if (motionMode !== "reduced") {
          const t = (frame * arc.speed + arc.phase) % 1;
          const comet = quadBezierPoint(
            { x: a.pt.x, y: a.pt.y },
            { x: pullX, y: pullY },
            { x: b.pt.x, y: b.pt.y },
            t,
          );
          ctx.fillStyle = isHighlighted ? "#D92B3A" : arc.color;
          ctx.beginPath();
          ctx.arc(comet.x, comet.y, isHighlighted ? 3.2 : 2.1, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Sort nodes back-to-front by z for crisp painter's order
      const sorted = [...projected].sort((u, v) => u.pt.z - v.pt.z);
      for (const item of sorted) {
        const { node, pt } = item;
        const isSel = hoveredIdRef.current === node.id;
        const r = (node.kind === "domain" ? 5.2 : 3.6) * pt.scale * (isSel ? 1.45 : 1);

        // Soft halo
        ctx.fillStyle = isSel ? "rgba(217, 43, 58, 0.22)" : "rgba(0, 106, 78, 0.14)";
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, r + 4.5, 0, Math.PI * 2);
        ctx.fill();

        // Core node
        ctx.globalAlpha = pt.depthAlpha;
        ctx.fillStyle = isSel ? "#D92B3A" : node.color;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 1.4;
        ctx.stroke();

        // Label for front-facing or hovered nodes
        if (pt.z > 10 || isSel) {
          ctx.font = `${isSel ? "700" : "600"} ${node.kind === "domain" ? 10.5 : 9.5}px var(--font-jetbrains-mono), monospace`;
          ctx.fillStyle = isSel ? "#D92B3A" : "#0F1E1A";
          ctx.fillText(node.label, pt.x + r + 5, pt.y + 3);
        }
        ctx.globalAlpha = 1;
      }
    };

    draw();

    return () => {
      cancelAnimationFrame(raf);
      io.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("resize", resize);
      canvas.removeEventListener("pointerdown", onPointerDown);
      canvas.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("pointerup", onPointerUp);
      canvas.removeEventListener("pointerleave", onPointerLeave);
    };
  }, [arcs, motionMode, nodes]);

  return (
    <div className="nakshi-card relative overflow-hidden rounded-3xl p-4">
      <div className="flex items-center justify-between gap-2 border-b border-[#E5DFD3] pb-2.5">
        <div className="flex items-center gap-2">
          <Globe2 className="h-4 w-4 text-[#006A4E]" />
          <span className="font-display text-xs font-bold uppercase tracking-wider text-[#0F1E1A]">
            3D Sovereign Orbital Nexus
          </span>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-[#006A4E]/10 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[#006A4E]">
          <Sparkles className="h-3 w-3 text-[#C26D2D]" /> 9 Domains · 10 Locales · Drag to Spin
        </span>
      </div>

      <div className="relative h-[300px] w-full cursor-grab active:cursor-grabbing">
        <canvas ref={canvasRef} className="h-full w-full touch-none" />

        {/* Floating typed telemetry callout */}
        <div className="pointer-events-none absolute right-2 bottom-2 left-2 flex items-center justify-between rounded-xl border border-[#E5DFD3] bg-white/90 px-3 py-1.5 backdrop-blur-md">
          {hoveredNode ? (
            <>
              <span className="font-mono text-[11px] font-bold text-[#006A4E]">
                {hoveredNode.label} <span className="text-[#4B5D57]">· {hoveredNode.subtitle}</span>
              </span>
              <span className="rounded bg-[#D92B3A]/10 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-[#D92B3A]">
                {hoveredNode.kind}
              </span>
            </>
          ) : (
            <>
              <span className="font-mono text-[10px] text-[#4B5D57]">
                Hover any orbital node to illuminate cross-script routes
              </span>
              <span className="font-mono text-[10px] font-semibold text-[#C26D2D]">60fps Pure TS 3D</span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
