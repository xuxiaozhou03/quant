import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, BarChart3, FlaskConical, LayoutDashboard, LoaderCircle } from "lucide-react";
import { Badge } from "../ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { getStaticJson } from "../../lib/data-client";
import { ManifestSchema } from "../../lib/contracts";
import { columnarToRows, type DataRow } from "../../lib/market";
import { formatPercent } from "../../lib/format";
import {
  MarketDailySchema,
  MarketLeadersIndexSchema,
  MarketLeadersYearSchema,
  type MarketLeaderItem,
  type MarketCategorySnapshot,
} from "../../lib/market-contracts";

type DailyRow = DataRow & { date: string };
type MarketSnapshot = {
  date: string;
  top: MarketLeaderItem[];
  bottom: MarketLeaderItem[];
  categories: MarketCategorySnapshot[];
  sample_count: number;
};

const navigation = [
  { label: "市场", icon: LayoutDashboard, active: true },
  { label: "ETF", icon: BarChart3, active: false },
  { label: "研究", icon: FlaskConical, active: false },
  { label: "回测", icon: Activity, active: false },
];

function numeric(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function ReturnValue({ value }: { value: unknown }) {
  const n = typeof value === "number" && Number.isFinite(value) ? value : null;
  const tone = n === null || n === 0 ? "text-muted-foreground" : n > 0 ? "text-rose-600" : "text-emerald-600";
  return <span className={`font-medium tabular-nums ${tone}`}>{formatPercent(n)}</span>;
}

function MetricCard({ label, value, detail, tone }: { label: string; value: string; detail: string; tone?: "up" | "down" }) {
  return (
    <Card className="gap-2 py-4">
      <CardContent className="px-4">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className={`mt-2 text-2xl font-semibold tracking-tight tabular-nums ${tone === "up" ? "text-rose-600" : tone === "down" ? "text-emerald-600" : ""}`}>{value}</p>
        <p className="mt-1 text-xs text-muted-foreground">{detail}</p>
      </CardContent>
    </Card>
  );
}

function LeaderTable({ title, items, direction }: { title: string; items: MarketLeaderItem[]; direction: "up" | "down" }) {
  const Icon = direction === "up" ? ArrowUp : ArrowDown;
  return (
    <Card className="min-w-0 gap-0 py-0">
      <CardHeader className="flex flex-row items-center justify-between border-b px-4 py-3">
        <CardTitle className="flex items-center gap-2 text-sm"><Icon className={`size-4 ${direction === "up" ? "text-rose-600" : "text-emerald-600"}`} />{title}</CardTitle>
        <span className="text-xs text-muted-foreground">当日收益</span>
      </CardHeader>
      <CardContent className="p-0">
        {items.length === 0 ? <p className="px-4 py-8 text-center text-sm text-muted-foreground">该日期暂无榜单数据</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[390px] text-sm">
              <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-4 py-2 text-left font-medium">ETF</th><th className="px-3 py-2 text-left font-medium">分类</th><th className="px-4 py-2 text-right font-medium">1日</th><th className="px-4 py-2 text-right font-medium">20日</th></tr></thead>
              <tbody>
                {items.slice(0, 8).map((item) => (
                  <tr key={item.code} className="border-t border-border/70">
                    <td className="px-4 py-3"><a href={"#/etfs/" + encodeURIComponent(item.code)} className="block max-w-32 truncate font-medium hover:underline">{item.name}</a><div className="text-[11px] text-muted-foreground">{item.code}</div></td>
                    <td className="max-w-28 truncate px-3 py-3 text-xs text-muted-foreground">{item.category_name ?? "其他"}</td>
                    <td className="px-4 py-3 text-right"><ReturnValue value={item.return_1d} /></td>
                    <td className="px-4 py-3 text-right"><ReturnValue value={item.return_20d} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function CategoryTable({ categories }: { categories: MarketCategorySnapshot[] }) {
  return (
    <Card className="min-w-0 gap-0 py-0">
      <CardHeader className="border-b px-4 py-3"><CardTitle className="text-sm">细分类表现</CardTitle></CardHeader>
      <CardContent className="p-0">
        {categories.length === 0 ? <p className="px-4 py-8 text-center text-sm text-muted-foreground">该日期暂无分类汇总</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead className="bg-muted/50 text-xs text-muted-foreground"><tr><th className="px-4 py-2 text-left font-medium">分类</th><th className="px-3 py-2 text-right font-medium">ETF数</th><th className="px-3 py-2 text-right font-medium">上涨 / 下跌</th><th className="px-3 py-2 text-right font-medium">平均涨幅</th><th className="px-4 py-2 text-right font-medium">中位涨幅</th></tr></thead>
              <tbody>{categories.map((item) => (
                <tr key={item.category_id + item.category_name} className="border-t border-border/70">
                  <td className="px-4 py-3"><span className="text-xs text-muted-foreground">{item.category_parent_name} · </span><span className="font-medium">{item.category_name}</span></td>
                  <td className="px-3 py-3 text-right tabular-nums">{item.count}</td>
                  <td className="px-3 py-3 text-right tabular-nums text-xs">{item.advancers} / {item.decliners}</td>
                  <td className="px-3 py-3 text-right"><ReturnValue value={item.mean_return_1d} /></td>
                  <td className="px-4 py-3 text-right"><ReturnValue value={item.median_return_1d} /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function MarketOverview() {
  const [dailyRows, setDailyRows] = useState<DailyRow[]>([]);
  const [selectedDate, setSelectedDate] = useState("");
  const [manifestDate, setManifestDate] = useState("");
  const [universeCount, setUniverseCount] = useState(0);
  const [leadersIndex, setLeadersIndex] = useState<Record<string, string>>({});
  const [snapshot, setSnapshot] = useState<MarketSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [leadersLoading, setLeadersLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        setLoading(true);
        setError("");
        const manifest = await getStaticJson("manifest.json", ManifestSchema);
        if (!manifest.datasets?.market_daily || !manifest.datasets.market_leaders_index) {
          throw new Error("数据清单缺少市场总览所需的数据集路径");
        }
        const [daily, index] = await Promise.all([
          getStaticJson(manifest.datasets.market_daily, MarketDailySchema),
          getStaticJson(manifest.datasets.market_leaders_index, MarketLeadersIndexSchema),
        ]);
        if (cancelled) return;
        const rows = columnarToRows(daily) as DailyRow[];
        rows.sort((a, b) => a.date.localeCompare(b.date));
        setDailyRows(rows);
        setManifestDate(manifest.latest_feature_date);
        setUniverseCount(manifest.universe.etf_count);
        setLeadersIndex(index.years);
        setSelectedDate(rows.some((row) => row.date === manifest.latest_feature_date)
          ? manifest.latest_feature_date
          : rows.at(-1)?.date ?? "");
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "市场数据加载失败");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!selectedDate) return;
    const path = leadersIndex[selectedDate.slice(0, 4)];
    if (typeof path !== "string" || path.length === 0) {
      setSnapshot(null);
      return;
    }
    const yearPath: string = path;
    let cancelled = false;
    async function loadLeaders() {
      try {
        setLeadersLoading(true);
        const year = await getStaticJson(yearPath, MarketLeadersYearSchema);
        const found = year.dates.find((item) => item.date === selectedDate);
        if (!cancelled) setSnapshot(found ?? null);
      } catch {
        if (!cancelled) setSnapshot(null);
      } finally {
        if (!cancelled) setLeadersLoading(false);
      }
    }
    void loadLeaders();
    return () => { cancelled = true; };
  }, [selectedDate, leadersIndex]);

  const dates = useMemo(() => dailyRows.map((row) => row.date), [dailyRows]);
  const dateIndex = dates.indexOf(selectedDate);
  const current = dailyRows.find((row) => row.date === selectedDate);
  const latest = selectedDate === manifestDate;
  const advancers = numeric(current?.return_1d_advancers);
  const decliners = numeric(current?.return_1d_decliners);
  const unchanged = numeric(current?.return_1d_unchanged);
  const valid = numeric(current?.return_1d_count);
  const stateLabel = String(current?.market_state ?? "insufficient");
  const stateText: Record<string, string> = {
    strong_normal_risk: "偏强 · 常态风险",
    weak_normal_risk: "偏弱 · 常态风险",
    strong_high_risk: "偏强 · 高风险",
    weak_high_risk: "偏弱 · 高风险",
    insufficient: "样本不足",
  };

  if (loading) return <main className="mx-auto flex min-h-screen max-w-5xl items-center justify-center px-4"><div className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />正在读取市场数据…</div></main>;
  if (error) return <main className="mx-auto flex min-h-screen max-w-5xl items-center justify-center px-4"><Card className="w-full max-w-md"><CardContent className="space-y-3 p-5"><p className="font-medium">市场数据暂时无法加载</p><p role="alert" className="break-words text-sm text-muted-foreground">{error}</p><button className="text-sm font-medium underline" onClick={() => window.location.reload()}>重新加载</button></CardContent></Card></main>;

  return (
    <main className="min-h-screen bg-background pb-24 text-foreground">
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 px-3 pb-6 pt-3 sm:px-5">
        <section className="flex items-center justify-between gap-2 rounded-xl border border-border bg-card px-3 py-2.5">
          <button aria-label="上一个交易日" disabled={dateIndex <= 0} onClick={() => setSelectedDate(dates[dateIndex - 1] ?? selectedDate)} className="rounded-md p-2 hover:bg-muted disabled:opacity-30"><ArrowLeft className="size-4" /></button>
          <div className="min-w-0 flex-1 text-center">
            <label htmlFor="market-date" className="block text-[11px] text-muted-foreground">交易日期</label>
            <input id="market-date" aria-label="交易日期" type="date" min={dates[0]} max={dates.at(-1)} value={selectedDate} onChange={(event) => setSelectedDate(event.target.value)} className="mt-0.5 max-w-full bg-transparent text-center text-sm font-semibold tabular-nums outline-none" />
            <div className="mt-0.5 flex items-center justify-center gap-1.5"><Badge variant={latest ? "secondary" : "outline"}>{latest ? "最新交易日" : "历史快照"}</Badge><span className="text-[10px] text-muted-foreground">样本池 {universeCount} 只</span></div>
          </div>
          <button aria-label="下一个交易日" disabled={dateIndex < 0 || dateIndex >= dates.length - 1} onClick={() => setSelectedDate(dates[dateIndex + 1] ?? selectedDate)} className="rounded-md p-2 hover:bg-muted disabled:opacity-30"><ArrowRight className="size-4" /></button>
        </section>

        <section className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <MetricCard label="上涨 ETF" value={String(advancers)} detail={`有效样本 ${valid}`} tone="up" />
          <MetricCard label="下跌 ETF" value={String(decliners)} detail={`平盘 ${unchanged}`} tone="down" />
          <MetricCard label="上涨占比" value={formatPercent(current?.return_1d_advancing_ratio)} detail="当日横截面" />
          <MetricCard label="平均 / 中位涨幅" value={`${formatPercent(current?.return_1d_mean)} / ${formatPercent(current?.return_1d_median)}`} detail="当日收益分布" />
        </section>

        <Card className="gap-3 py-4">
          <CardHeader className="flex flex-row items-center justify-between px-4">
            <CardTitle className="text-sm">市场宽度</CardTitle>
            <Badge variant="outline">{stateText[stateLabel] ?? stateLabel}</Badge>
          </CardHeader>
          <CardContent className="px-4">
            <div className="flex h-3 overflow-hidden rounded-full bg-muted" aria-label={`上涨 ${advancers}，下跌 ${decliners}，平盘 ${unchanged}`}>
              <div className="bg-rose-500" style={{ width: `${valid ? advancers / valid * 100 : 0}%` }} />
              <div className="bg-emerald-500" style={{ width: `${valid ? decliners / valid * 100 : 0}%` }} />
              <div className="bg-muted-foreground/35" style={{ width: `${valid ? unchanged / valid * 100 : 0}%` }} />
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
              <div><p className="text-muted-foreground">上涨</p><p className="mt-1 font-semibold tabular-nums text-rose-600">{formatPercent(current?.return_1d_advancing_ratio)}</p></div>
              <div><p className="text-muted-foreground">下跌</p><p className="mt-1 font-semibold tabular-nums text-emerald-600">{formatPercent(current?.return_1d_declining_ratio)}</p></div>
              <div><p className="text-muted-foreground">平盘</p><p className="mt-1 font-semibold tabular-nums">{formatPercent(current?.return_1d_unchanged_ratio)}</p></div>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-border pt-3 text-xs sm:grid-cols-4">
              <div><span className="text-muted-foreground">涨幅 90 分位</span><p className="mt-1 font-medium"><ReturnValue value={current?.return_1d_p90} /></p></div>
              <div><span className="text-muted-foreground">涨幅 10 分位</span><p className="mt-1 font-medium"><ReturnValue value={current?.return_1d_p10} /></p></div>
              <div><span className="text-muted-foreground">最大涨幅</span><p className="mt-1 font-medium"><ReturnValue value={current?.return_1d_max} /></p></div>
              <div><span className="text-muted-foreground">最大跌幅</span><p className="mt-1 font-medium"><ReturnValue value={current?.return_1d_min} /></p></div>
            </div>
          </CardContent>
        </Card>

        <CategoryTable categories={snapshot?.categories ?? []} />
        <div className="grid min-w-0 grid-cols-1 gap-3 lg:grid-cols-2">
          <LeaderTable title="涨幅领先" items={snapshot?.top ?? []} direction="up" />
          <LeaderTable title="跌幅靠后" items={snapshot?.bottom ?? []} direction="down" />
        </div>
        <p className="px-1 text-[11px] leading-5 text-muted-foreground">{leadersLoading ? "正在读取当日分类与排名…" : "历史排名按当前 ETF 样本池计算，不代表历史时点成分。市场状态是描述性统计，不构成收益预测。"}</p>
      </div>

      <nav aria-label="移动端底部导航" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-border bg-background/95 px-2 pb-[max(env(safe-area-inset-bottom),0.5rem)] pt-2 backdrop-blur sm:hidden">
        {navigation.map(({ label, icon: Icon, active }) => <a key={label} href={label === "市场" ? "#/" : label === "ETF" ? "#/etfs" : label === "研究" ? "#/research" : "#/backtests"} aria-current={active ? "page" : undefined} className={active ? "flex flex-col items-center gap-1 py-1 text-xs font-medium text-primary" : "flex flex-col items-center gap-1 py-1 text-xs text-muted-foreground"}><Icon aria-hidden="true" className="size-5" />{label}</a>)}
      </nav>
    </main>
  );
}
