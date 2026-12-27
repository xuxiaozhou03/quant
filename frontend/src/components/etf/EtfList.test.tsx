import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import EtfList from "./EtfList";
import { staticDataClient } from "../../lib/data-client";

const metadata = [
  { code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", scale: 100 },
  { code: "159915.SZ", name: "创业板ETF", category_id: "broad", category_name: "创业板", category_parent_name: "宽基指数", scale: 80 },
  { code: "518880.SH", name: "黄金ETF", category_id: "commodity", category_name: "黄金", category_parent_name: "商品", scale: 60 },
];
const latest = {
  schema_version: 1,
  dataset: "etf_latest",
  feature_date: "2026-12-25",
  universe: { etf_count: 3, membership_mode: "current_filtered_universe_not_point_in_time" },
  fields: ["code", "return_1d", "return_5d", "return_20d", "return_60d", "return_120d", "return_250d"],
  data: [
    ["510300.SH", 0.01, 0.02, 0.03, 0.04, null, null],
    ["159915.SZ", -0.02, -0.01, 0.05, 0.06, null, null],
    ["518880.SH", null, 0.03, -0.01, 0.02, null, null],
  ],
};
const manifest = {
  latest_feature_date: "2026-12-25",
  universe: { etf_count: 3 },
  etfs: metadata,
  datasets: { etf_latest: "analysis/etf/latest.json" },
};

afterEach(() => {
  staticDataClient.clear();
  vi.unstubAllGlobals();
});

describe("ETF list", () => {
  it("loads the current ETF universe and renders all return periods", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const payload = String(input).endsWith("/manifest.json") ? manifest : latest;
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetcher);
    render(<EtfList />);
    expect(await screen.findByText("沪深300ETF")).toBeInTheDocument();
    expect(screen.getByText("创业板ETF")).toBeInTheDocument();
    expect(screen.getByText("黄金ETF")).toBeInTheDocument();
    expect(screen.getByText("特征日期 2026-12-25 · 全市场样本排名")).toBeInTheDocument();
    for (const period of ["1日", "5日", "20日", "60日", "120日", "250日"]) {
      expect(screen.getByRole("button", { name: new RegExp(`^${period}import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import EtfList from "./EtfList";
import { staticDataClient } from "../../lib/data-client";

const metadata = [
  { code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", scale: 100 },
  { code: "159915.SZ", name: "创业板ETF", category_id: "broad", category_name: "创业板", category_parent_name: "宽基指数", scale: 80 },
  { code: "518880.SH", name: "黄金ETF", category_id: "commodity", category_name: "黄金", category_parent_name: "商品", scale: 60 },
];
const latest = {
  schema_version: 1,
  dataset: "etf_latest",
  feature_date: "2026-12-25",
  universe: { etf_count: 3, membership_mode: "current_filtered_universe_not_point_in_time" },
  fields: ["code", "return_1d", "return_5d", "return_20d", "return_60d", "return_120d", "return_250d"],
  data: [
    ["510300.SH", 0.01, 0.02, 0.03, 0.04, null, null],
    ["159915.SZ", -0.02, -0.01, 0.05, 0.06, null, null],
    ["518880.SH", null, 0.03, -0.01, 0.02, null, null],
  ],
};
const manifest = {
  latest_feature_date: "2026-12-25",
  universe: { etf_count: 3 },
  etfs: metadata,
  datasets: { etf_latest: "analysis/etf/latest.json" },
};

afterEach(() => {
  staticDataClient.clear();
  vi.unstubAllGlobals();
});

describe("ETF list", () => {
  it("loads the current ETF universe and renders all return periods", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const payload = String(input).endsWith("/manifest.json") ? manifest : latest;
      return new Response(JSON.stringify(payload), { status: 200, headers: { "Content-Type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetcher);
    render(<EtfList />);
    expect(await screen.findByText("沪深300ETF")).toBeInTheDocument();
    expect(screen.getByText("创业板ETF")).toBeInTheDocument();
    expect(screen.getByText("黄金ETF")).toBeInTheDocument();
    expect(screen.getByText("特征日期 2026-12-25 · 全市场样本排名")).toBeInTheDocument();
    for (const period of ["1日", "5日", "20日", "60日", "120日", "250日"]) {
      expect(screen.getByRole("button", { name: ) })).toBeInTheDocument();
    }
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
  });

  it("sorts by a selected return period and keeps missing values last", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => new Response(
      JSON.stringify(String(input).endsWith("/manifest.json") ? manifest : latest),
      { status: 200, headers: { "Content-Type": "application/json" } },
    )));
    render(<EtfList />);
    await screen.findByText("沪深300ETF");
    fireEvent.click(screen.getByRole("button", { name: /1日/ }));
    const table = screen.getByRole("table");
    const names = within(table).getAllByRole("row").slice(1).map((row) => row.textContent ?? "");
    expect(names[0]).toContain("沪深300ETF");
    expect(names[1]).toContain("创业板ETF");
    expect(names[2]).toContain("黄金ETF");
  });

  it("shows a visible error when the manifest cannot be loaded", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    render(<EtfList />);
    expect(await screen.findByRole("alert")).toHaveTextContent("静态数据请求失败");
    expect(screen.getByText("ETF 数据暂时无法加载")).toBeInTheDocument();
  });
});
