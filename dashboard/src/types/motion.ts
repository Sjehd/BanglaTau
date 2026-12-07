export type MotionTier = "hyper" | "full" | "balanced" | "reduced";

export type SpringPresetName = "snappy" | "liquid" | "magnetic" | "impact";

export interface MotionPhysicsConfig {
  readonly stiffness: number;
  readonly damping: number;
  readonly mass: number;
}

export interface Vec2D {
  readonly x: number;
  readonly y: number;
}

export interface Vec3D {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export interface ProjectedPoint {
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly scale: number;
  readonly depthAlpha: number;
}

export type OrbitalNodeKind = "domain" | "locale";

export interface OrbitalNode {
  readonly id: string;
  readonly label: string;
  readonly subtitle: string;
  readonly kind: OrbitalNodeKind;
  readonly color: string;
  readonly pos: Vec3D;
}

export interface OrbitalArc {
  readonly id: string;
  readonly fromIndex: number;
  readonly toIndex: number;
  readonly color: string;
  readonly speed: number;
  readonly phase: number;
}

export interface SparkParticle {
  readonly id: number;
  readonly x: number;
  readonly y: number;
  readonly vx: number;
  readonly vy: number;
  readonly size: number;
  readonly color: string;
  readonly life: number;
}

export interface SparkBurstTrigger {
  readonly id: number;
  readonly x: number;
  readonly y: number;
}

export type ScrambleCharset = "hex" | "bangla" | "latin" | "mixed";

export type SimulatorStepEvent =
  | { readonly simulator: "a2a"; readonly mode: "cooperative" | "attack"; readonly peerIndex: number }
  | { readonly simulator: "causal"; readonly scrappy: boolean; readonly activeStep: number }
  | { readonly simulator: "southasia"; readonly localeIndex: number }
  | { readonly simulator: "merkle"; readonly leafIndex: number; readonly scrubbed: boolean }
  | { readonly simulator: "b2b"; readonly day: number; readonly activeParty: number };
