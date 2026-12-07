import { loadObservatoryDataServer } from "@/lib/observatory";
import { ObservatoryApp } from "@/components/ObservatoryApp";

export default function HomePage() {
  const data = loadObservatoryDataServer();
  return <ObservatoryApp data={data} />;
}
