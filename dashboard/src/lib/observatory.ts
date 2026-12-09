import fs from "node:fs";
import path from "node:path";
import { ObservatoryPayloadSchema, type ObservatoryPayload } from "@/types/observatory";

export function getBasePath(): string {
  const raw = (process.env.NEXT_PUBLIC_BASE_PATH ?? "").trim().replace(/\/+$/, "");
  if (!raw) return "";
  return raw.startsWith("/") ? raw : `/${raw}`;
}

export function withBasePath(relPath: string): string {
  const cleanRel = relPath.startsWith("/") ? relPath : `/${relPath}`;
  return `${getBasePath()}${cleanRel}`;
}

export function loadObservatoryDataServer(): ObservatoryPayload {
  const filePath = path.join(process.cwd(), "public", "data", "observatory-v21.json");
  const raw: unknown = JSON.parse(fs.readFileSync(filePath, "utf-8"));
  return ObservatoryPayloadSchema.parse(raw);
}

export async function fetchObservatoryDataClient(): Promise<ObservatoryPayload> {
  const url = withBasePath("/data/observatory-v21.json");
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch observatory data from ${url}: ${res.status}`);
  }
  const raw: unknown = await res.json();
  return ObservatoryPayloadSchema.parse(raw);
}
