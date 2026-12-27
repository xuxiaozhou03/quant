import { useEffect, useState } from "react";
import EtfList from "./components/etf/EtfList";
import MarketOverview from "./components/market/MarketOverview";

export default function App() {
  const [hash, setHash] = useState(() => window.location.hash);
  useEffect(() => {
    const update = () => setHash(window.location.hash);
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  return hash.startsWith("#/etfs") || hash.startsWith("#/etf")
    ? <EtfList />
    : <MarketOverview />;
}
