/**
 * Optional Observatory DB adapter.
 *
 * When NEXT_PUBLIC_SUPABASE_URL is configured, reads leaderboard snapshots and
 * records arena votes via Supabase PostgREST/RPC.
 * When unset, falls back to local static JSON under dashboard/public/data/.
 */

export type LeaderboardSnapshotRow = {
  model: string;
  domain: string;
  condition: string;
  n_tasks: number;
  pass_at_1: number | null;
  pass_at_2: number | null;
  pass_at_3: number | null;
  pass_at_4: number | null;
  total_cost_usd: number;
  cost_per_resolved_usd: number | null;
  c0_delta: number | null;
  computed_at?: string;
};

export type ArenaWinner = "a" | "b" | "tie";
export type ArenaCondition = "C0" | "C1" | "C2" | "C3";

export type ArenaVoteInput = {
  modelA: string;
  modelB: string;
  winner: ArenaWinner;
  condition: ArenaCondition;
  voterFingerprintHash: string;
};

export type ArenaModelRating = {
  model: string;
  before: number;
  after: number;
};

export type ArenaVoteResult = {
  ok: boolean;
  model_a?: ArenaModelRating;
  model_b?: ArenaModelRating;
  winner?: ArenaWinner;
  condition?: ArenaCondition;
  error?: string;
};

export type SupabaseConfig = {
  url: string;
  anonKey: string;
};

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

function getEnv(name: "NEXT_PUBLIC_SUPABASE_URL" | "NEXT_PUBLIC_SUPABASE_ANON_KEY"): string {
  const value = process.env[name];
  return typeof value === "string" ? value.trim() : "";
}

export function getSupabaseConfig(): SupabaseConfig | null {
  const url = getEnv("NEXT_PUBLIC_SUPABASE_URL").replace(/\/+$/, "");
  const anonKey = getEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY");
  if (url === "") return null;
  return { url, anonKey };
}

export function isSupabaseConfigured(): boolean {
  return getSupabaseConfig() !== null;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
}

async function fetchJson<T>(url: string, init: RequestInit, fetchImpl: FetchLike): Promise<T> {
  const res = await fetchImpl(url, init);
  const text = await res.text();
  const parsed: unknown = text.length > 0 ? JSON.parse(text) : null;
  if (!res.ok) {
    const rec = asRecord(parsed);
    const message = rec !== null && typeof rec.message === "string" ? rec.message : `HTTP ${res.status}`;
    throw new Error(message);
  }
  return parsed as T;
}

async function loadLocalLeaderboard(fetchImpl: FetchLike): Promise<LeaderboardSnapshotRow[]> {
  // Static fallback shipped with the dashboard (optional file).
  const res = await fetchImpl("/data/leaderboard_snapshots.json");
  if (!res.ok) return [];
  const data: unknown = await res.json();
  if (!Array.isArray(data)) return [];

  const rows: LeaderboardSnapshotRow[] = [];
  for (const item of data) {
    const rec = asRecord(item);
    if (rec === null) continue;
    if (
      typeof rec.model === "string" &&
      typeof rec.domain === "string" &&
      typeof rec.condition === "string" &&
      typeof rec.n_tasks === "number"
    ) {
      rows.push({
        model: rec.model,
        domain: rec.domain,
        condition: rec.condition,
        n_tasks: rec.n_tasks,
        pass_at_1: typeof rec.pass_at_1 === "number" ? rec.pass_at_1 : null,
        pass_at_2: typeof rec.pass_at_2 === "number" ? rec.pass_at_2 : null,
        pass_at_3: typeof rec.pass_at_3 === "number" ? rec.pass_at_3 : null,
        pass_at_4: typeof rec.pass_at_4 === "number" ? rec.pass_at_4 : null,
        total_cost_usd: typeof rec.total_cost_usd === "number" ? rec.total_cost_usd : 0,
        cost_per_resolved_usd:
          typeof rec.cost_per_resolved_usd === "number" ? rec.cost_per_resolved_usd : null,
        c0_delta: typeof rec.c0_delta === "number" ? rec.c0_delta : null,
        ...(typeof rec.computed_at === "string" ? { computed_at: rec.computed_at } : {}),
      });
    }
  }
  return rows;
}

export async function fetchLeaderboardSnapshots(
  opts: { model?: string; limit?: number; fetchImpl?: FetchLike } = {},
): Promise<LeaderboardSnapshotRow[]> {
  const cfg = getSupabaseConfig();
  const fetchImpl: FetchLike = opts.fetchImpl ?? fetch;
  if (cfg === null) {
    const rows = await loadLocalLeaderboard(fetchImpl);
    return typeof opts.model === "string" ? rows.filter((r) => r.model === opts.model) : rows;
  }

  const params = new URLSearchParams();
  params.set(
    "select",
    "model,domain,condition,n_tasks,pass_at_1,pass_at_2,pass_at_3,pass_at_4,total_cost_usd,cost_per_resolved_usd,c0_delta,computed_at",
  );
  params.set("order", "model.asc,domain.asc,condition.asc");
  if (typeof opts.model === "string" && opts.model.length > 0) params.set("model", `eq.${opts.model}`);
  if (typeof opts.limit === "number") params.set("limit", String(opts.limit));

  const headers: Record<string, string> = { Accept: "application/json" };
  if (cfg.anonKey !== "") {
    headers.apikey = cfg.anonKey;
    headers.Authorization = `Bearer ${cfg.anonKey}`;
  }

  return fetchJson<LeaderboardSnapshotRow[]>(
    `${cfg.url}/rest/v1/leaderboard_snapshots?${params.toString()}`,
    { method: "GET", headers },
    fetchImpl,
  );
}

export async function recordArenaVote(
  input: ArenaVoteInput,
  opts: { fetchImpl?: FetchLike } = {},
): Promise<ArenaVoteResult> {
  const cfg = getSupabaseConfig();
  const fetchImpl: FetchLike = opts.fetchImpl ?? fetch;
  if (cfg === null) {
    // Local fallback: no-op, keep UI usable offline.
    return { ok: false, error: "Supabase not configured (local static mode)" };
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  if (cfg.anonKey !== "") {
    headers.apikey = cfg.anonKey;
    headers.Authorization = `Bearer ${cfg.anonKey}`;
  }

  try {
    const result = await fetchJson<unknown>(
      `${cfg.url}/rest/v1/rpc/record_arena_vote`,
      {
        method: "POST",
        headers,
        body: JSON.stringify({
          p_model_a: input.modelA,
          p_model_b: input.modelB,
          p_winner: input.winner,
          p_condition: input.condition,
          p_voter_hash: input.voterFingerprintHash,
        }),
      },
      fetchImpl,
    );
    const rec = asRecord(result);
    if (rec === null) return { ok: false, error: "Invalid RPC response" };

    const modelA = asRecord(rec.model_a);
    const modelB = asRecord(rec.model_b);
    return {
      ok: rec.ok === true,
      ...(modelA !== null &&
      typeof modelA.model === "string" &&
      typeof modelA.before === "number" &&
      typeof modelA.after === "number"
        ? { model_a: { model: modelA.model, before: modelA.before, after: modelA.after } }
        : {}),
      ...(modelB !== null &&
      typeof modelB.model === "string" &&
      typeof modelB.before === "number" &&
      typeof modelB.after === "number"
        ? { model_b: { model: modelB.model, before: modelB.before, after: modelB.after } }
        : {}),
      ...(rec.winner === "a" || rec.winner === "b" || rec.winner === "tie" ? { winner: rec.winner } : {}),
      ...(rec.condition === "C0" || rec.condition === "C1" || rec.condition === "C2" || rec.condition === "C3"
        ? { condition: rec.condition }
        : {}),
      ...(typeof rec.error === "string" ? { error: rec.error } : {}),
    };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}
