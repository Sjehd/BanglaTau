import { z } from "zod";

export const DomainSpecSchema = z.object({
  id: z.string(),
  brand: z.string(),
  summary: z.string(),
  root_tasks: z.number().int().nonnegative(),
  easy: z.number().int().nonnegative(),
  hard: z.number().int().nonnegative(),
  refusal: z.number().int().nonnegative(),
  bangla: z.number().int().nonnegative(),
  mixed: z.number().int().nonnegative(),
  kb_circulars: z.number().int().nonnegative(),
  is_v1_core: z.boolean(),
  tool_count: z.number().int().nonnegative(),
});

export const ConditionSpecSchema = z.object({
  id: z.string(),
  key: z.string(),
  label_en: z.string(),
  label_bn: z.string(),
  user_dialogue: z.string(),
  policy_lang: z.string(),
  tool_desc_lang: z.string(),
  surface_mode: z.string(),
  category: z.string(),
  linked_manifest: z.string(),
  linked_tasks: z.number().int().nonnegative(),
  cli_command: z.string(),
});

export const ManifestRecordSchema = z.object({
  version: z.string(),
  package_version: z.string(),
  created: z.string(),
  total_tasks: z.number().int().nonnegative(),
  conditions: z.array(z.string()),
  per_domain_counts: z.record(z.string(), z.number().int().nonnegative()),
  manifest_sha256: z.string(),
  condition_fingerprint_sha256: z.string(),
  has_sha256sums: z.boolean(),
  path: z.string(),
});

export const ReleaseMilestoneSchema = z.object({
  release: z.string(),
  codename: z.string(),
  conditions: z.string(),
  cumulative_tasks: z.number().int().nonnegative(),
  added_tasks: z.number().int().nonnegative(),
  highlights: z.array(z.string()),
});

export const VerificationGateSchema = z.object({
  id: z.string(),
  label: z.string(),
  detail: z.string(),
  ok: z.boolean(),
});

export const FederatedNodeSchema = z.object({
  node_id: z.string(),
  organization: z.string(),
  public_split_version: z.string(),
  private_holdout_tasks: z.number().int().nonnegative(),
  merkle_root: z.string(),
  rotating_window: z.string(),
  signature: z.string(),
});

export const ObservatoryPayloadSchema = z.object({
  schema: z.literal("banglatau-observatory-v20"),
  version: z.string(),
  commit_sha: z.string(),
  zero_fabricated_data: z.literal(true),
  summary: z.object({
    canonical_tasks: z.number().int().nonnegative(),
    root_domain_tasks: z.number().int().nonnegative(),
    v1_core_tasks: z.number().int().nonnegative(),
    v10_1000_tasks: z.number().int().nonnegative(),
    v10_lite_tasks: z.number().int().nonnegative(),
    train_tasks: z.number().int().nonnegative(),
    conditions_count: z.number().int().nonnegative(),
    manifests_count: z.number().int().nonnegative(),
    kb_circulars_count: z.number().int().nonnegative(),
    domains_count: z.number().int().nonnegative(),
    cross_domain_included: z.boolean(),
    local_api_cost_usd: z.number().nonnegative(),
  }),
  domains: z.array(DomainSpecSchema),
  conditions: z.array(ConditionSpecSchema),
  manifests: z.array(ManifestRecordSchema),
  milestones: z.array(ReleaseMilestoneSchema),
  federation: z.object({
    schema: z.string(),
    registry_digest: z.string(),
    canonical_public_tasks: z.number().int().nonnegative(),
    verified: z.boolean(),
    nodes: z.array(FederatedNodeSchema),
  }),
  verification_gates: z.array(VerificationGateSchema),
  leaderboard: z.object({
    status: z.string(),
    policy_note: z.string(),
    entries: z.array(z.unknown()),
  }),
  artifact_sha256: z.string(),
});

export type DomainSpec = z.infer<typeof DomainSpecSchema>;
export type ConditionSpec = z.infer<typeof ConditionSpecSchema>;
export type ManifestRecord = z.infer<typeof ManifestRecordSchema>;
export type ReleaseMilestone = z.infer<typeof ReleaseMilestoneSchema>;
export type VerificationGate = z.infer<typeof VerificationGateSchema>;
export type ObservatoryPayload = z.infer<typeof ObservatoryPayloadSchema>;

import type { MotionTier } from "@/types/motion";

export type MotionMode = MotionTier;
export type LangMode = "en" | "bn" | "banglish";
