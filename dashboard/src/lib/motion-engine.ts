import type {
  MotionPhysicsConfig,
  MotionTier,
  ProjectedPoint,
  SpringPresetName,
  Vec2D,
  Vec3D,
} from "@/types/motion";

export const SPRING_SNAPPY: MotionPhysicsConfig = {
  stiffness: 420,
  damping: 30,
  mass: 0.85,
} as const;

export const SPRING_LIQUID: MotionPhysicsConfig = {
  stiffness: 180,
  damping: 22,
  mass: 1.05,
} as const;

export const SPRING_MAGNETIC: MotionPhysicsConfig = {
  stiffness: 320,
  damping: 20,
  mass: 0.75,
} as const;

export const SPRING_IMPACT: MotionPhysicsConfig = {
  stiffness: 520,
  damping: 24,
  mass: 0.9,
} as const;

export const SPRING_PRESETS: Readonly<Record<SpringPresetName, MotionPhysicsConfig>> = {
  snappy: SPRING_SNAPPY,
  liquid: SPRING_LIQUID,
  magnetic: SPRING_MAGNETIC,
  impact: SPRING_IMPACT,
};

export function rotateX(v: Vec3D, angleRad: number): Vec3D {
  const cos = Math.cos(angleRad);
  const sin = Math.sin(angleRad);
  return {
    x: v.x,
    y: v.y * cos - v.z * sin,
    z: v.y * sin + v.z * cos,
  };
}

export function rotateY(v: Vec3D, angleRad: number): Vec3D {
  const cos = Math.cos(angleRad);
  const sin = Math.sin(angleRad);
  return {
    x: v.x * cos + v.z * sin,
    y: v.y,
    z: -v.x * sin + v.z * cos,
  };
}

export function project3D(
  v: Vec3D,
  centerX: number,
  centerY: number,
  focalLength: number,
  cameraZ: number,
): ProjectedPoint {
  const dz = Math.max(40, cameraZ - v.z);
  const scale = focalLength / dz;
  const depthAlpha = Math.max(0.24, Math.min(1, (v.z + 180) / 340));
  return {
    x: centerX + v.x * scale,
    y: centerY + v.y * scale,
    z: v.z,
    scale,
    depthAlpha,
  };
}

export function cubicBezierPoint(
  p0: Vec2D,
  p1: Vec2D,
  p2: Vec2D,
  p3: Vec2D,
  tRaw: number,
): Vec2D {
  const t = Math.max(0, Math.min(1, tRaw));
  const mt = 1 - t;
  const mt2 = mt * mt;
  const t2 = t * t;
  return {
    x: mt2 * mt * p0.x + 3 * mt2 * t * p1.x + 3 * mt * t2 * p2.x + t2 * t * p3.x,
    y: mt2 * mt * p0.y + 3 * mt2 * t * p1.y + 3 * mt * t2 * p2.y + t2 * t * p3.y,
  };
}

export function quadBezierPoint(p0: Vec2D, cp: Vec2D, p2: Vec2D, tRaw: number): Vec2D {
  const t = Math.max(0, Math.min(1, tRaw));
  const mt = 1 - t;
  return {
    x: mt * mt * p0.x + 2 * mt * t * cp.x + t * t * p2.x,
    y: mt * mt * p0.y + 2 * mt * t * cp.y + t * t * p2.y,
  };
}

/**
 * Deterministic 32-bit PRNG (Mulberry32) so particle fields and orbital nodes
 * are 100% deterministic and hydration-safe across SSR and CSR.
 */
export function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return (): number => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function isHighMotion(tier: MotionTier): boolean {
  return tier === "hyper" || tier === "full";
}

export function isHyperMotion(tier: MotionTier): boolean {
  return tier === "hyper";
}
