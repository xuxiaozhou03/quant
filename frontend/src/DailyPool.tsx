import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, Check, ChevronRight, LoaderCircle, Play, SkipForward } from "lucide-react";
import { Badge } from "./components/ui/badge";
import { Card, CardContent } from "./components/ui/card";
import { getStaticJson } from "./lib/data-client";
import { ColumnarDatasetSchema, ManifestSchema, type EtfManifestItem } from "./lib/contracts";

type Decision = "selected" | "skipped";
type DailyState = { decisions: Record<string, Decision>; progress: number };
type Bar = { date: string; open: number; high: number; low: number; close: number; volume: number; middle?: number; upper?: number; lower?: number };
const today = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};
const storageKey = (date: string) => `quant:daily-pool:${date}`;
function readState(date: string): DailyState {
  try {
    const raw = localStorage.getItem(storageKey(date));
    if (!raw) return { decisions: {}, progress: 0 };
    const value = JSON.parse(raw) as Partial<DailyState>;
    return { decisions: value.decisions && typeof value.decisions === "object" ? value.decisions : {}, progress: Number.isInteger(value.progress) && (value.progress ?? -1) >= 0 ? value.progress! : 0 };
  } catch { return { decisions: {}, progress: 0 }; }
}
function saveState(date: string, state: DailyState) {
  try { localStorage.setItem(storageKey(date), JSON.stringify(state)); } catch { /* Storage may be disabled or full. */ }
}
function firstPending(items: EtfManifestItem[], decisions: Record<string, Decision>) {
  const index = items.findIndex((item) => !decisions[item.code]);
  return index < 0 ? items.length : index;
}
function aggregateBars(source: Bar[], period: "week" | "month"): Bar[] {
  const groups = new Map<string, Bar[]>();
  for (const bar of source) {
    const date = new Date(`${bar.date.slice(0, 10)}T00:00:00Z`);
    let key = bar.date.slice(0, 7);
    if (period === "week") {
      const day = (date.getUTCDay() + 6) % 7;
      date.setUTCDate(date.getUTCDate() - day);
      key = date.toISOString().slice(0, 10);
    }
    const group = groups.get(key) ?? [];
    group.push(bar);
    groups.set(key, group);
  }
  return [...groups.entries()].map(([date, group]) => ({
    date,
    open: group[0]?.open ?? 0,
    high: Math.max(...group.map((bar) => bar.high)),
    low: Math.min(...group.map((bar) => bar.low)),
    close: group[group.length - 1]?.close ?? 0,
    volume: group.reduce((sum, bar) => sum + bar.volume, 0),
  }));
}
function toBars(dataset: { fields?: string[]; data?: unknown[][] }): Bar[] {
  const fields = dataset.fields ?? [];
  const index = (names: string[]) => fields.findIndex((field) => names.includes(field.toLowerCase()));
  const dateI = index(["date", "trade_date", "datetime", "day", "日期"]);
  const openI = index(["open", "open_price", "开盘"]);
  const highI = index(["high", "high_price", "最高"]);
  const lowI = index(["low", "low_price", "最低"]);
  const closeI = index(["close", "close_price", "收盘"]);
  const volumeI = index(["volume", "vol", "成交量"]);
  if ([dateI, openI, highI, lowI, closeI].some((i) => i < 0)) return [];
  return (dataset.data ?? []).flatMap((row) => {
    const rawDate = String(row[dateI] ?? "");
    const date = /^\\d{8}$/.test(rawDate) ? `${rawDate.slice(0, 4)}-${rawDate.slice(4, 6)}-${rawDate.slice(6, 8)}` : rawDate.slice(0, 10);
    const open = Number(row[openI]), high = Number(row[highI]), low = Number(row[lowI]), close = Number(row[closeI]);
    const volume = volumeI >= 0 ? Number(row[volumeI] ?? 0) : 0;
    if (![open, high, low, close].every(Number.isFinite) || !date) return [];
    return [{ date, open, high, low, close, volume: Number.isFinite(volume) ? volume : 0 }];
  }).sort((a, b) => a.date.localeCompare(b.date));
}
function withBoll(source: Bar[], count: number): Bar[] {
  const all = source.map((bar, i) => {
    if (i < 19) return bar;
    const values = source.slice(i - 19, i + 1).map((item) => item.close);
    const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
    const deviation = Math.sqrt(values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / values.length);
    return { ...bar, middle: mean, upper: mean + 2 * deviation, lower: mean - 2 * deviation };
  });
  return all.slice(-count);
}
function linePath(values: Array<number | undefined>, x: (i: number) => number, y: (v: number) => number) {
  return values.map((value, i) => value === undefined ? "" : `${i === 0 || values[i - 1] === undefined ? "M" : "L"}${x(i).toFixed(1)},${y(value).toFixed(1)}`).filter(Boolean).join(" ");
}
function KlineChart({ title, bars, count }: { title: string; bars: Bar[]; count: number }) {
  const width = 720, top = 14, priceBottom = 145, volumeBottom = 184;
  if (!bars.length) return <section className="rounded-xl border bg-card p-3"><div className="mb-2 flex items-center justify-between"><b className="text-sm">{title}</b><span className="text-xs text-muted-foreground">最近 {count} 根</span></div><div className="flex h-28 items-center justify-center rounded-lg bg-muted/40 text-xs text-muted-foreground">暂无可用 K 线数据</div></section>;
  const maxPrice = Math.max(...bars.map((b) => Math.max(b.high, b.upper ?? b.high)));
  const minPrice = Math.min(...bars.map((b) => Math.min(b.low, b.lower ?? b.low)));
  const range = Math.max(maxPrice - minPrice, 0.0001);
  const y = (value: number) => top + (maxPrice - value) / range * (priceBottom - top);
  const x = (i: number) => 12 + i * ((width - 24) / bars.length) + ((width - 24) / bars.length) / 2;
  const step = (width - 24) / bars.length;
  const candleWidth = Math.max(2, Math.min(8, step * 0.62));
  const volumeMax = Math.max(1, ...bars.map((b) => b.volume));
  const dates = [bars[0]?.date, bars[Math.floor((bars.length - 1) / 2)]?.date, bars[bars.length - 1]?.date].filter(Boolean);
  const dateLabel = (value: string) => value.length >= 10 ? value.slice(5) : value;
  return <section className="rounded-xl border bg-card p-3">
    <div className="mb-1 flex items-center justify-between"><b className="text-sm">{title}</b><span className="text-xs text-muted-foreground">最近 {Math.min(count, bars.length)} 根 · BOLL(20,2)</span></div>
    <div className="flex items-center gap-3 text-[10px] text-muted-foreground"><span className="text-sky-500">上轨</span><span className="text-amber-500">中轨</span><span className="text-violet-500">下轨</span><span>成交量</span></div>
    <svg viewBox={`0 0 ${width} 198`} role="img" aria-label={`${title} K线与布林带`} className="block h-[118px] w-full sm:h-[150px]" preserveAspectRatio="none">
      {[0, 0.5, 1].map((ratio) => <line key={ratio} x1="8" x2={width - 8} y1={top + ratio * (priceBottom - top)} y2={top + ratio * (priceBottom - top)} stroke="currentColor" opacity=".09" strokeDasharray="3 4" />)}
      <path d={linePath(bars.map((b) => b.upper), x, y)} fill="none" stroke="#0ea5e9" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      <path d={linePath(bars.map((b) => b.middle), x, y)} fill="none" stroke="#f59e0b" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      <path d={linePath(bars.map((b) => b.lower), x, y)} fill="none" stroke="#8b5cf6" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      {bars.map((bar, i) => {
        const up = bar.close >= bar.open;
        const color = up ? "#e05252" : "#16a36a";
        const bodyTop = Math.min(y(bar.open), y(bar.close));
        const bodyHeight = Math.max(1.5, Math.abs(y(bar.open) - y(bar.close)));
        return <g key={bar.date}><line x1={x(i)} x2={x(i)} y1={y(bar.high)} y2={y(bar.low)} stroke={color} strokeWidth="1" vectorEffect="non-scaling-stroke"/><rect x={x(i) - candleWidth / 2} y={bodyTop} width={candleWidth} height={bodyHeight} fill={color}/><rect x={x(i) - candleWidth / 2} y={priceBottom + 4 + (volumeBottom - priceBottom - 5) * (1 - bar.volume / volumeMax)} width={candleWidth} height={(volumeBottom - priceBottom - 5) * bar.volume / volumeMax} fill={color} opacity=".55"/></g>;
      })}
    </svg>
    <div className="flex justify-between px-1 text-[10px] tabular-nums text-muted-foreground">{dates.map((date, i) => <span key={i}>{dateLabel(date ?? "")}</span>)}</div>
  </section>;
}

export default function DailyPool() {
  const [items, setItems] = useState<EtfManifestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [hash, setHash] = useState(window.location.hash);
  const date = today();
  const [daily, setDaily] = useState<DailyState>(() => readState(date));
  useEffect(() => {
    const onHash = () => setHash(window.location.hash);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => {
    let active = true;
    getStaticJson("manifest.json", ManifestSchema).then((manifest) => {
      if (active) setItems(manifest.etfs ?? []);
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : "ETF 清单加载失败");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => { saveState(date, daily); }, [date, daily]);
  const routeCode = hash.startsWith("#/etf/") ? decodeURIComponent(hash.slice(6).split("/")[0] ?? "") : "";
  const selected = items.filter((item) => daily.decisions[item.code] === "selected");
  const nextIndex = useMemo(() => firstPending(items, daily.decisions), [items, daily.decisions]);
  const current = items[nextIndex];
  const detail = items.find((item) => item.code === routeCode);
  const selectionMode = hash === "#/select" || hash.startsWith("#/select/");
  const chartItem = selectionMode ? current : detail;
  const chartPath = chartItem?.kline_path;
  const [chartData, setChartData] = useState<Bar[]>([]);
  const [chartLoading, setChartLoading] = useState(false);
  useEffect(() => {
    let active = true;
    setChartData([]);
    if (!chartItem || !chartPath) { setChartLoading(false); return; }
    setChartLoading(true);
    getStaticJson(chartPath, ColumnarDatasetSchema).then((dataset) => {
      if (active) setChartData(toBars(dataset));
    }).catch(() => { if (active) setChartData([]); }).finally(() => { if (active) setChartLoading(false); });
    return () => { active = false; };
  }, [chartItem?.code, chartPath]);
  const decide = (decision: Decision) => {
    if (!current) return;
    const decisions = { ...daily.decisions, [current.code]: decision };
    const progress = firstPending(items, decisions);
    setDaily({ decisions, progress });
  };
  const backHome = () => { window.location.hash = ""; };
  if (loading) return <main className="flex min-h-screen items-center justify-center text-sm text-muted-foreground"><LoaderCircle className="mr-2 size-4 animate-spin"/>读取 ETF 列表…</main>;
  if (error) return <main className="flex min-h-screen items-center justify-center p-6"><p role="alert" className="text-sm text-destructive">{error}</p></main>;
  if (selectionMode || detail) {
    const item = chartItem;
    const dailyBars = withBoll(chartData, 120);
    const weeklyBars = withBoll(aggregateBars(chartData, "week"), 100);
    const monthlyBars = withBoll(aggregateBars(chartData, "month"), 60);
    return <main className="min-h-screen bg-background px-3 pb-28 pt-3 sm:px-6">
      <div className="mx-auto max-w-5xl space-y-3">
        <div className="flex items-center justify-between"><button onClick={backHome} className="inline-flex items-center gap-2 text-sm text-muted-foreground"><ArrowLeft className="size-4"/>返回首页</button>{selectionMode && <span className="text-xs text-muted-foreground">{Math.min(nextIndex + 1, items.length)} / {items.length} · 已入池 {selected.length}</span>}</div>
        {item ? <><div className="flex items-center justify-between gap-3"><div><h1 className="text-lg font-semibold">{item.name}</h1><p className="text-xs text-muted-foreground">{item.code} · {item.category_name ?? "ETF"}</p></div>{selectionMode && <Badge variant="secondary">待选择</Badge>}</div>
          {chartLoading ? <div className="flex h-40 items-center justify-center text-xs text-muted-foreground"><LoaderCircle className="mr-2 size-4 animate-spin"/>读取图表数据…</div> : <div className="space-y-2"><KlineChart title="日 K" bars={dailyBars} count={120}/><KlineChart title="周 K" bars={weeklyBars} count={100}/><KlineChart title="月 K" bars={monthlyBars} count={60}/></div>}
          {!chartLoading && !chartData.length && <p className="text-center text-xs text-muted-foreground">当前 ETF 尚未配置 K 线数据文件（kline_path）。</p>}
        </> : <div className="rounded-xl border p-8 text-center"><b>今天已经浏览完全部 ETF</b><p className="mt-2 text-sm text-muted-foreground">今日入池 {selected.length} 只</p></div>}
      </div>
      {selectionMode && item && <div className="fixed inset-x-0 bottom-0 z-20 border-t bg-background/95 p-3 pb-[max(env(safe-area-inset-bottom),12px)] backdrop-blur"><div className="mx-auto grid max-w-5xl grid-cols-2 gap-2"><button onClick={() => decide("skipped")} className="flex h-12 items-center justify-center gap-2 rounded-lg border bg-card text-sm font-medium"><SkipForward className="size-4"/>下一个</button><button onClick={() => decide("selected")} className="flex h-12 items-center justify-center gap-2 rounded-lg bg-primary text-sm font-medium text-primary-foreground"><Check className="size-4"/>加入当天池</button></div></div>}
    </main>;
  }
  return <main className="min-h-screen bg-background px-3 pb-8 pt-4 sm:px-6"><div className="mx-auto max-w-5xl space-y-4">
    <div className="flex items-center justify-between"><div><h1 className="text-lg font-semibold">当天入选 ETF 池</h1><p className="mt-1 text-xs text-muted-foreground">{date} · {selected.length} 只</p></div><Badge variant="secondary">{selected.length} 只</Badge></div>
    <button onClick={() => { const index = firstPending(items, daily.decisions); window.location.hash = index >= items.length ? "#/select/done" : "#/select"; }} className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary text-sm font-medium text-primary-foreground"><Play className="size-4"/>继续选</button>
    <Card><CardContent className="p-0">{selected.length ? selected.map((item) => <button key={item.code} onClick={() => { window.location.hash = `#/etf/${encodeURIComponent(item.code)}`; }} className="flex w-full items-center justify-between border-b px-4 py-3 text-left last:border-0 hover:bg-muted/40"><span><span className="block text-sm font-medium">{item.name}</span><span className="text-xs text-muted-foreground">{item.code}</span></span><ChevronRight className="size-4 text-muted-foreground"/></button>) : <p className="px-4 py-10 text-center text-sm text-muted-foreground">今天还没有入选 ETF，点击「继续选」开始浏览。</p>}</CardContent></Card>
  </div></main>;
}
