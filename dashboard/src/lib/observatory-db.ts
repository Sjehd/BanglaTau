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

export type ArenaVoteInput = {
  modelA: string;
  modelB: string;
  winner: "a" | "b" | "tie";
  condition: "C0" | "C1" | "C2" | "C3";
  voterFingerprintHash: string;
};

export type ArenaVoteResult = {
  ok: boolean;
  model_a?: { model: string; before: number; after: number };
  model_b?: { model: string; before: number; after: number };
  winner?: string;
  condition?: string;
  error?: string;
};

type FetchLike = typeof fetch;

function getEnv(name: string): string {
  // Next.js exposes NEXT_PUBLIC_* to the client bundle.
  const v = (process.env[name] ?? "").trim();
  return v;
}

export function getSupabaseConfig(): { url: string; anonKey: string } | null {
  const url = getEnv("NEXT_PUBLIC_SUPABASE_URL").replace(/\/+$/, "");
  const anonKey = getEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY");
  if (!url) return null;
  return { url, anonKey };
}

export function isSupabaseConfigured(): boolean {
  return getSupabaseConfig() !== null;
}

async function fetchJson<T>(url: string, init: RequestInit, fetchImpl: FetchLike): Promise<T> {
  const res = await fetchImpl(url, init);
  const text = await res.text();
  const data = text ? (JSON.parse(text) as unknown) : null;
  if (!res.ok) {
    const msg =
      typeof data === "object" && data !== null && "message" in data
        ? String((data as { message?: unknown }).message)
        : `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data as T;
}

async function loadLocalLeaderboard(): Promise<LeaderboardSnapshotRow[]> {
  // Static fallback shipped with the dashboard (optional file).
  const res = await fetch("/data/leaderboard_snapshots.json");
  if (!res.ok) return [];
  const data = (await res.json()) as unknown;
  return Array.isArray(data) ? (data as LeaderboardSnapshotRow[]) : [];
}

export async function fetchLeaderboardSnapshots(
  opts: { model?: string; limit?: number; fetchImpl?: FetchLike } = {},
): Promise<LeaderboardSnapshotRow[]> {
  const cfg = getSupabaseConfig();
  const fetchImpl = opts.fetchImpl ?? fetch;
  if (!cfg) {
    const rows = await loadLocalLeaderboard();
    return opts.model ? rows.filter((r) => r.model === opts.model) : rows;
  }

  const params = new URLSearchParams();
  params.set("select", "model,domain,condition,n_tasks,pass_at_1,pass_at_2,pass_at_3,pass_at_4,total_cost_usd,cost_per_resolved_usd,c0_delta,computed_at");
  params.set("order", "model.asc,domain.asc,condition.asc");
  if (opts.model) params.set("model", `eq.${opts.model}`);
  if (opts.limit) params.set("limit", String(opts.limit));

  const headers: Record<string, string> = { Accept: "application/json" };
  if (cfg.anonKey) {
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
  const fetchImpl = opts.fetchImpl ?? fetch;
  if (!cfg) {
    // Local fallback: no-op, keep UI usable offline.
    return { ok: false, error: "Supabase not configured (local static mode)" };
  }

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  if (cfg.anonKey) {
    headers.apikey = cfg.anonKey;
    headers.Authorization = `Bearer ${cfg.anonKey}`;
  }

  try {
    return await fetchJson<ArenaVoteResult>(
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
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : String(err) };
  }
}
