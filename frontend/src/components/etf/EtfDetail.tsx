import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowLeft, BarChart3, FlaskConical, LayoutDashboard, LoaderCircle } from "lucide-react";
import { Badge } from "../ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { getStaticJson } from "../../lib/data-client";
import {
  ColumnarDatasetSchema,
  EtfFeatureHistorySchema,
  EtfKlineSchema,
  ManifestSchema,
  type EtfManifestItem,
} from "../../lib/contracts";
import { columnarToRows, type DataRow } from "../../lib/market";
import { formatMoney, formatNumber, formatPercent, toFiniteNumber } from "../../lib/format";

type RangeValue = "60" | "120" | "250" | "500" | "1000" | "all";
type SeriesRow = DataRow & { date: string };

const navigation = [
  { label: "市场", icon: LayoutDashboard, href: "#/" },
  { label: "ETF", icon: BarChart3, href: "#/etfs" },
  { label: "研究", icon: FlaskConical, href: "#/research" },
  { label: "回测", icon: Activity, href: "#/backtests" },
];

function Metric({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="min-w-0 border-b border-border/70 py-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 truncate text-sm font-semibold tabular-nums">{value}</p>
      {detail ? <p className="mt-0.5 truncate text-[11px] text-muted-foreground">{detail}</p> : null}
    </div>
  );
}

function ChartCard({ title, rows, field, formatter }: {
  title: string;
  rows: SeriesRow[];
  field: string;
  formatter: (value: number) => string;
}) {
  const valid = rows.map((row, index) => ({
    index,
    date: row.date,
    value: toFiniteNumber(row[field]),
  })).filter((point): point is { index: number; date: string; value: number } => point.value !== null);

  if (valid.length < 2) {
    return <Card className="gap-0 py-0"><CardHeader className="border-b px-4 py-3"><CardTitle className="text-sm">{title}</CardTitle></CardHeader><CardContent className="px-4 py-10 text-center text-sm text-muted-foreground">暂无足够历史数据</CardContent></Card>;
  }

  const width = 720;
  const height = 210;
  const left = 58;
  const right = 14;
  const top = 14;
  const bottom = 30;
  let min = Math.min(...valid.map((point) => point.value));
  let max = Math.max(...valid.map((point) => point.value));
  if (min === max) {
    const pad = Math.abs(max || 1) * 0.05;
    min -= pad;
    max += pad;
  }
  const x = (index: number) => left + index / Math.max(1, rows.length - 1) * (width - left - right);
  const y = (value: number) => top + (max - value) / (max - min) * (height - top - bottom);
  const points = valid.map((point) => `${x(point.index).toFixed(1)},${y(point.value).toFixed(1)}`).join(" ");
  const grid = [0, 1, 2, 3].map((step) => {
    const value = max - (max - min) * step / 3;
    const yPos = y(value);
    return { value, yPos };
  });

  return (
    <Card className="min-w-0 gap-0 py-0">
      <CardHeader className="border-b px-4 py-3"><CardTitle className="text-sm">{title}</CardTitle></CardHeader>
      <CardContent className="px-2 pb-3 pt-4 sm:px-4">
        <svg role="img" aria-label={`${title}历史走势`} viewBox={`0 0 ${width} ${height}`} className="block w-full overflow-visible text-primary">
          {grid.map(({ value, yPos }) => (
            <g key={yPos}>
              <line x1={left} y1={yPos} x2={width - right} y2={yPos} stroke="currentColor" opacity="0.12" strokeDasharray="3 4" />
              <text x={left - 8} y={yPos + 3} textAnchor="end" fill="currentColor" opacity="0.6" fontSize="10">{formatter(value)}</text>
            </g>
          ))}
          <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          <text x={left} y={height - 5} fill="currentColor" opacity="0.55" fontSize="10">{rows[0]?.date ?? ""}</text>
          <text x={width - right} y={height - 5} textAnchor="end" fill="currentColor" opacity="0.55" fontSize="10">{rows[rows.length - 1]?.date ?? ""}</text>
        </svg>
      </CardContent>
    </Card>
  );
}

function rankLabel(value: unknown): string {
  const number = toFiniteNumber(value);
  return number === null ? "—" : Math.trunc(number).toLocaleString("zh-CN");
}

function percentile(value: unknown): string {
  const number = toFiniteNumber(value);
  return number === null ? "—" : formatPercent(number / 100);
}

function SnapshotGrid({ snapshot }: { snapshot: Record<string, unknown> }) {
  const metrics: Array<[string, string, (value: unknown) => string]> = [
    ["1 日收益", "return_1d", formatPercent],
    ["5 日收益", "return_5d", formatPercent],
    ["20 日收益", "return_20d", formatPercent],
    ["60 日收益", "return_60d", formatPercent],
    ["120 日收益", "return_120d", formatPercent],
    ["250 日收益", "return_250d", formatPercent],
    ["20 日波动", "volatility_20d", formatPercent],
    ["60 日波动", "volatility_60d", formatPercent],
    ["250 日波动", "volatility_250d", formatPercent],
    ["20 日最大回撤", "max_drawdown_20d", formatPercent],
    ["60 日最大回撤", "max_drawdown_60d", formatPercent],
    ["250 日最大回撤", "max_drawdown_250d", formatPercent],
    ["20 日均成交额", "amount_ma_20d", formatMoney],
    ["PE 历史分位", "pe_percentile", percentile],
    ["PB 历史分位", "pb_percentile", percentile],
    ["PS 历史分位", "ps_percentile", percentile],
  ];
  return (
    <Card className="gap-0 py-0">
      <CardHeader className="border-b px-4 py-3"><CardTitle className="text-sm">最新特征快照</CardTitle></CardHeader>
      <CardContent className="grid grid-cols-2 gap-x-5 px-4 pb-2 sm:grid-cols-4">
        {metrics.map(([label, key, format]) => <Metric key={key} label={label} value={format(snapshot[key])} />)}
      </CardContent>
    </Card>
  );
}

function ValuationCard({ kind, rows }: { kind: string; rows: DataRow[] }) {
  const latest = rows[rows.length - 1];
  return (
    <div className="rounded-lg border border-border/70 px-3 py-3">
      <p className="text-xs text-muted-foreground">{kind} 估值</p>
      <p className="mt-1 text-lg font-semibold tabular-nums">{formatNumber(latest?.value, 2)}</p>
      <p className="mt-1 text-xs text-muted-foreground">历史分位 {percentile(latest?.historical_percentile)}</p>
    </div>
  );
}

function Navigation() {
  return (
    <nav aria-label="移动端底部导航" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-border bg-background/95 px-2 pb-[max(env(safe-area-inset-bottom),0.5rem)] pt-2 backdrop-blur sm:hidden">
      {navigation.map(({ label, icon: Icon, href }) => <a key={label} href={href} aria-current={label === "ETF" ? "page" : undefined} className={label === "ETF" ? "flex flex-col items-center gap-1 py-1 text-xs font-medium text-primary" : "flex flex-col items-center gap-1 py-1 text-xs text-muted-foreground"}><Icon aria-hidden="true" className="size-5" />{label}</a>)}
    </nav>
  );
}

export default function EtfDetail({ code }: { code: string }) {
  const [item, setItem] = useState<EtfManifestItem | null>(null);
  const [snapshot, setSnapshot] = useState<Record<string, unknown>>({});
  const [klines, setKlines] = useState<SeriesRow[]>([]);
  const [features, setFeatures] = useState<SeriesRow[]>([]);
  const [valuations, setValuations] = useState<Record<string, DataRow[]>>({ PE: [], PB: [], PS: [] });
  const [featureDate, setFeatureDate] = useState("");
  const [range, setRange] = useState<RangeValue>("250");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        setLoading(true);
        setError("");
        const manifest = await getStaticJson("manifest.json", ManifestSchema);
        const selected = manifest.etfs?.find((entry) => entry.code === code);
        if (!selected) throw new Error(`找不到 ETF：${code}`);
        if (!selected.kline_path || !selected.feature_path) throw new Error("ETF 历史数据路径不完整");
        const paths = selected.valuation_paths ?? {};
        const [kline, feature, pe, pb, ps] = await Promise.all([
          getStaticJson(selected.kline_path, EtfKlineSchema),
          getStaticJson(selected.feature_path, EtfFeatureHistorySchema),
          paths.PE ? getStaticJson(paths.PE, ColumnarDatasetSchema) : Promise.resolve(null),
          paths.PB ? getStaticJson(paths.PB, ColumnarDatasetSchema) : Promise.resolve(null),
          paths.PS ? getStaticJson(paths.PS, ColumnarDatasetSchema) : Promise.resolve(null),
        ]);
        if (kline.code !== code || feature.code !== code) throw new Error("ETF 历史数据代码与详情页不一致");
        const klineRows = columnarToRows(kline) as SeriesRow[];
        const featureRows = columnarToRows(feature) as SeriesRow[];
        const latest = selected.latest ?? featureRows[featureRows.length - 1] ?? {};
        if (!cancelled) {
          setItem(selected);
          setSnapshot(latest);
          setKlines(klineRows);
          setFeatures(featureRows);
          setFeatureDate(String(latest.feature_date ?? selected.feature_date ?? manifest.latest_feature_date));
          setValuations({
            PE: pe ? columnarToRows(pe) : [],
            PB: pb ? columnarToRows(pb) : [],
            PS: ps ? columnarToRows(ps) : [],
          });
        }
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "ETF 详情加载失败");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [code]);

  const visibleKlines = useMemo(() => {
    const count = range === "all" ? klines.length : Number(range);
    return klines.slice(-count);
  }, [klines, range]);
  const visibleFeatures = useMemo(() => {
    const count = range === "all" ? features.length : Number(range);
    return features.slice(-count);
  }, [features, range]);

  if (loading) return <main className="flex min-h-screen items-center justify-center px-4"><div className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />正在读取 ETF 历史数据…</div></main>;
  if (error || !item) return <main className="flex min-h-screen items-center justify-center px-4"><Card className="w-full max-w-md"><CardContent className="space-y-3 p-5"><p className="font-medium">ETF 详情暂时无法加载</p><p role="alert" className="break-words text-sm text-muted-foreground">{error || "ETF 数据不存在"}</p><div className="flex gap-4 text-sm"><a className="underline" href="#/etfs">返回 ETF 列表</a><button className="underline" onClick={() => window.location.reload()}>重新加载</button></div></CardContent></Card><Navigation /></main>;

  return (
    <main className="min-h-screen bg-background pb-24 text-foreground">
      <div className="mx-auto w-full max-w-6xl space-y-3 px-3 pb-6 pt-3 sm:px-5">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <a href="#/etfs" className="inline-flex items-center gap-1 hover:text-foreground"><ArrowLeft className="size-3.5" />ETF 列表</a>
          <span>/</span><span>{item.code}</span>
        </div>
        <section className="flex min-w-0 items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-lg font-semibold tracking-tight">{item.name}</h1>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span>{item.code}</span>
              {item.category_name ? <Badge variant="secondary">{item.category_name}</Badge> : null}
              {item.index_name ? <span>跟踪 {item.index_name}</span> : null}
            </div>
            <p className="mt-1 text-[11px] text-muted-foreground">特征日期 {featureDate} · 前复权历史行情</p>
          </div>
          <Badge variant="outline">{klines.length.toLocaleString("zh-CN")} 个交易日</Badge>
        </section>

        <section className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Card className="gap-1 py-3"><CardContent className="px-3"><p className="text-xs text-muted-foreground">20 日收益</p><p className="mt-1 text-xl font-semibold tabular-nums">{formatPercent(snapshot.return_20d)}</p><p className="mt-1 text-[11px] text-muted-foreground">全市场排名 {rankLabel(snapshot.return_20d_rank)}</p></CardContent></Card>
          <Card className="gap-1 py-3"><CardContent className="px-3"><p className="text-xs text-muted-foreground">60 日收益</p><p className="mt-1 text-xl font-semibold tabular-nums">{formatPercent(snapshot.return_60d)}</p><p className="mt-1 text-[11px] text-muted-foreground">全市场排名 {rankLabel(snapshot.return_60d_rank)}</p></CardContent></Card>
          <Card className="gap-1 py-3"><CardContent className="px-3"><p className="text-xs text-muted-foreground">20 日波动</p><p className="mt-1 text-xl font-semibold tabular-nums">{formatPercent(snapshot.volatility_20d)}</p><p className="mt-1 text-[11px] text-muted-foreground">60 日 {formatPercent(snapshot.volatility_60d)}</p></CardContent></Card>
          <Card className="gap-1 py-3"><CardContent className="px-3"><p className="text-xs text-muted-foreground">基金规模</p><p className="mt-1 text-xl font-semibold tabular-nums">{formatMoney(item.scale)}</p><p className="mt-1 text-[11px] text-muted-foreground">20 日均成交额 {formatMoney(snapshot.amount_ma_20d)}</p></CardContent></Card>
        </section>

        <Card className="gap-0 py-0">
          <CardHeader className="flex flex-row items-center justify-between gap-3 border-b px-4 py-3">
            <div><CardTitle className="text-sm">历史区间</CardTitle><p className="mt-1 text-[11px] text-muted-foreground">区间切换仅更新已加载的历史序列</p></div>
            <select aria-label="历史区间" value={range} onChange={(event) => setRange(event.target.value as RangeValue)} className="h-9 shrink-0 rounded-md border border-border bg-background px-2 text-xs">
              <option value="60">最近 60 日</option><option value="120">最近 120 日</option><option value="250">最近 250 日</option><option value="500">最近 500 日</option><option value="1000">最近 1000 日</option><option value="all">全部历史</option>
            </select>
          </CardHeader>
          <CardContent className="px-4 py-3 text-xs text-muted-foreground">显示 {visibleKlines.length.toLocaleString("zh-CN")} / {klines.length.toLocaleString("zh-CN")} 个交易日</CardContent>
        </Card>

        <div className="grid min-w-0 grid-cols-1 gap-3 lg:grid-cols-2">
          <ChartCard title="前复权收盘价" rows={visibleKlines} field="close" formatter={(value) => formatNumber(value, 2)} />
          <ChartCard title="20 日收益率" rows={visibleFeatures} field="return_20d" formatter={formatPercent} />
        </div>
        <ChartCard title="成交额" rows={visibleKlines} field="amount" formatter={formatMoney} />
        <SnapshotGrid snapshot={snapshot} />

        <Card className="gap-0 py-0">
          <CardHeader className="border-b px-4 py-3"><CardTitle className="text-sm">跟踪指数估值</CardTitle><p className="text-xs text-muted-foreground">{item.index_name ?? "未配置跟踪指数"} {item.index_code ? `· ${item.index_code}` : ""}</p></CardHeader>
          <CardContent className="px-4 py-4">
            {Object.values(valuations).some((rows) => rows.length > 0) ? <div className="grid grid-cols-3 gap-2">{(["PE", "PB", "PS"] as const).map((kind) => <ValuationCard key={kind} kind={kind} rows={valuations[kind] ?? []} />)}</div> : <p className="py-4 text-center text-sm text-muted-foreground">暂无跟踪指数估值数据</p>}
            <p className="mt-3 text-[11px] leading-5 text-muted-foreground">估值按跟踪指数关联；ETF 自身历史溢价率等无数据项不作推算。</p>
          </CardContent>
        </Card>
      </div>
      <Navigation />
    </main>
  );
}
