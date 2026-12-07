import fs from "node:fs";
import path from "node:path";
import { ObservatoryPayloadSchema } from "@/types/observatory";
import { ObservatoryApp } from "@/components/ObservatoryApp";

function loadValidatedObservatoryData() {
  const filePath = path.join(process.cwd(), "public", "data", "observatory-v20.json");
  const raw: unknown = JSON.parse(fs.readFileSync(filePath, "utf-8"));
  return ObservatoryPayloadSchema.parse(raw);
}

export default function HomePage() {
  const data = loadValidatedObservatoryData();
  return <ObservatoryApp data={data} />;
}
