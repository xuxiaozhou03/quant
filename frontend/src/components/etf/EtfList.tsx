import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowDown, ArrowUpDown, BarChart3, FlaskConical, LayoutDashboard, LoaderCircle } from "lucide-react";
import { Card, CardContent } from "../ui/card";
import { Badge } from "../ui/badge";
import { getStaticJson } from "../../lib/data-client";
import { EtfLatestSchema, ManifestSchema } from "../../lib/contracts";
import { combineEtfRows, type EtfTableRow } from "../../lib/etf";
import { paginate, sortRows } from "../../lib/market";
import { formatMoney, formatPercent } from "../../lib/format";

type SortDirection = "asc" | "desc";
type Column = { key: string; label: string; numeric?: boolean };

const returnColumns: Column[] = [
  { key: "return_1d", label: "1日", numeric: true },
  { key: "return_5d", label: "5日", numeric: true },
  { key: "return_20d", label: "20日", numeric: true },
  { key: "return_60d", label: "60日", numeric: true },
  { key: "return_120d", label: "120日", numeric: true },
  { key: "return_250d", label: "250日", numeric: true },
];

const navigation = [
  { label: "市场", icon: LayoutDashboard },
  { label: "ETF", icon: BarChart3 },
  { label: "研究", icon: FlaskConical },
  { label: "回测", icon: Activity },
];

function ReturnValue({ value }: { value: unknown }) {
  const n = typeof value === "number" && Number.isFinite(value) ? value : null;
  const tone = n === null || n === 0 ? "text-muted-foreground" : n > 0 ? "text-rose-600" : "text-emerald-600";
  return <span className={`font-medium tabular-nums ${tone}`}>{formatPercent(n)}</span>;
}

function SortButton({ column, active, direction, onClick }: {
  column: Column;
  active: boolean;
  direction: SortDirection;
  onClick: () => void;
}) {
  return (
    <button type="button" onClick={onClick} className="inline-flex items-center justify-end gap-1 whitespace-nowrap font-medium hover:text-foreground">
      {column.label}
      {active ? (direction === "desc" ? <ArrowDown className="size-3" /> : <ArrowUpDown className="size-3" />) : <ArrowUpDown className="size-3 opacity-35" />}
    </button>
  );
}

export default function EtfList() {
  const [rows, setRows] = useState<EtfTableRow[]>([]);
  const [featureDate, setFeatureDate] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sortKey, setSortKey] = useState("scale");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(100);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        setLoading(true);
        setError("");
        const manifest = await getStaticJson("manifest.json", ManifestSchema);
        const path = manifest.datasets?.etf_latest;
        if (!manifest.etfs || !path) throw new Error("数据清单缺少 ETF 元数据或最新特征数据路径");
        const latest = await getStaticJson(path, EtfLatestSchema);
        if (manifest.etfs.length !== manifest.universe.etf_count) {
          throw new Error("ETF 元数据数量与样本池数量不一致");
        }
        const combined = combineEtfRows(manifest.etfs, latest);
        if (!cancelled) {
          setRows(combined);
          setFeatureDate(latest.feature_date);
          setPage(1);
        }
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "ETF 数据加载失败");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => { cancelled = true; };
  }, []);

  const sortedRows = useMemo(() => sortRows(rows, sortKey, sortDirection), [rows, sortKey, sortDirection]);
  const result = paginate(sortedRows, page, pageSize);

  function changeSort(key: string) {
    if (sortKey === key) setSortDirection((current) => current === "desc" ? "asc" : "desc");
    else {
      setSortKey(key);
      setSortDirection("desc");
    }
    setPage(1);
  }

  if (loading) return <main className="flex min-h-screen items-center justify-center px-4"><div className="flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="size-4 animate-spin" />正在读取 ETF 数据…</div></main>;
  if (error) return <main className="flex min-h-screen items-center justify-center px-4"><Card className="w-full max-w-md"><CardContent className="space-y-3 p-5"><p className="font-medium">ETF 数据暂时无法加载</p><p role="alert" className="break-words text-sm text-muted-foreground">{error}</p><button className="text-sm font-medium underline" onClick={() => window.location.reload()}>重新加载</button></CardContent></Card></main>;

  return (
    <main className="min-h-screen bg-background pb-24 text-foreground">
      <div className="w-full space-y-3 px-0 pb-6 pt-3">
        <div className="flex items-center justify-between gap-3 px-3 sm:px-5">
          <div className="min-w-0">
            <div className="flex items-center gap-2"><h1 className="text-base font-semibold tracking-tight">ETF</h1><Badge variant="secondary">{rows.length} 只</Badge></div>
            <p className="mt-1 text-xs text-muted-foreground">特征日期 {featureDate} · 全市场样本排名</p>
          </div>
          <div className="text-right text-xs text-muted-foreground">按表头排序</div>
        </div>

        <div className="overflow-x-auto border-y border-border">
          <table className="w-full min-w-[850px] border-separate border-spacing-0 text-sm">
            <thead className="sticky top-0 z-10 bg-muted/95 text-xs text-muted-foreground backdrop-blur">
              <tr>
                <th scope="col" className="sticky left-0 z-20 min-w-[172px] border-b border-r border-border bg-muted px-3 py-3 text-left">
                  <SortButton column={{ key: "name", label: "ETF" }} active={sortKey === "name"} direction={sortDirection} onClick={() => changeSort("name")} />
                </th>
                <th scope="col" className="min-w-[100px] border-b border-border px-3 py-3 text-right">
                  <SortButton column={{ key: "scale", label: "规模" }} active={sortKey === "scale"} direction={sortDirection} onClick={() => changeSort("scale")} />
                </th>
                {returnColumns.map((column) => (
                  <th key={column.key} scope="col" className="min-w-[86px] border-b border-border px-3 py-3 text-right">
                    <SortButton column={column} active={sortKey === column.key} direction={sortDirection} onClick={() => changeSort(column.key)} />
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.items.map((item) => (
                <tr key={item.code} className="group">
                  <th scope="row" className="sticky left-0 z-[1] border-b border-r border-border/70 bg-background px-3 py-3 text-left group-hover:bg-muted/60">
                    <a href={"#/etfs/" + encodeURIComponent(item.code)} className="block max-w-[150px] truncate text-[13px] font-medium hover:underline">{item.name}</a>
                    <div className="mt-0.5 flex max-w-[150px] items-center gap-1 truncate text-[10px] text-muted-foreground"><span>{item.code}</span>{item.category_name ? <><span>·</span><span className="truncate">{item.category_name}</span></> : null}</div>
                  </th>
                  <td className="border-b border-border/70 px-3 py-3 text-right text-xs tabular-nums">{formatMoney(item.scale)}</td>
                  {returnColumns.map((column) => (
                    <td key={column.key} className="border-b border-border/70 px-3 py-3 text-right text-xs"><ReturnValue value={item[column.key]} /></td>
                  ))}
                </tr>
              ))}
              {result.items.length === 0 ? <tr><td colSpan={8} className="px-4 py-12 text-center text-sm text-muted-foreground">暂无 ETF 数据</td></tr> : null}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between gap-2 px-3 text-xs sm:px-5">
          <span className="text-muted-foreground">共 {result.total} 只 · 第 {result.page}/{Math.max(result.totalPages, 1)} 页</span>
          <div className="flex items-center gap-2">
            <label htmlFor="etf-page-size" className="text-muted-foreground">每页</label>
            <select id="etf-page-size" aria-label="每页数量" value={pageSize} onChange={(event) => { setPageSize(Number(event.target.value)); setPage(1); }} className="h-8 rounded-md border border-border bg-background px-2 text-xs">
              {[100, 200, 500].map((size) => <option key={size} value={size}>{size}</option>)}
            </select>
            <button type="button" aria-label="上一页" disabled={result.page <= 1} onClick={() => setPage((current) => current - 1)} className="h-8 rounded-md border border-border px-2 disabled:opacity-35">上一页</button>
            <button type="button" aria-label="下一页" disabled={result.page >= result.totalPages} onClick={() => setPage((current) => current + 1)} className="h-8 rounded-md border border-border px-2 disabled:opacity-35">下一页</button>
          </div>
        </div>
      </div>

      <nav aria-label="移动端底部导航" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-border bg-background/95 px-2 pb-[max(env(safe-area-inset-bottom),0.5rem)] pt-2 backdrop-blur sm:hidden">
        {navigation.map(({ label, icon: Icon }) => <a key={label} href={label === "市场" ? "#/" : label === "ETF" ? "#/etfs" : label === "研究" ? "#/research" : "#/backtests"} aria-current={label === "ETF" ? "page" : undefined} className={label === "ETF" ? "flex flex-col items-center gap-1 py-1 text-xs font-medium text-primary" : "flex flex-col items-center gap-1 py-1 text-xs text-muted-foreground"}><Icon aria-hidden="true" className="size-5" />{label}</a>)}
      </nav>
    </main>
  );
}
