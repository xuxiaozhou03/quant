import { useEffect, useState } from "react";
import EtfDetail from "./components/etf/EtfDetail";
import EtfList from "./components/etf/EtfList";
import MarketOverview from "./components/market/MarketOverview";

export type AppRoute =
  | { page: "market" }
  | { page: "etfs" }
  | { page: "etf-detail"; code: string }
  | { page: "research" }
  | { page: "backtests" };

export function parseHashRoute(hash: string): AppRoute {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const section = parts[0];
  if (section === "etfs" || section === "etf") {
    if (!parts[1]) return { page: "etfs" };
    try {
      return { page: "etf-detail", code: decodeURIComponent(parts[1]) };
    } catch {
      return { page: "etfs" };
    }
  }
  if (section === "research") return { page: "research" };
  if (section === "backtests") return { page: "backtests" };
  return { page: "market" };
}

export default function App() {
  const [hash, setHash] = useState(() => window.location.hash);
  useEffect(() => {
    const update = () => setHash(window.location.hash);
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  const route = parseHashRoute(hash);
  if (route.page === "etf-detail") return <EtfDetail key={route.code} code={route.code} />;
  if (route.page === "etfs") return <EtfList />;
  return <MarketOverview />;
}
