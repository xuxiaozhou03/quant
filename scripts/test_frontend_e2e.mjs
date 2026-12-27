import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.FRONTEND_BASE_URL || "http://127.0.0.1:5174/quant/";
const browser = await chromium.launch({ headless: true });
const pageErrors = [];
const failedRequests = [];

const fixtures = {
  "manifest.json": {
    latest_feature_date: "2026-12-25",
    universe: { etf_count: 2 },
    etfs: [
      { code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", scale: 100, index_name: "沪深300", index_code: "000300.SH", feature_date: "2026-12-25", feature_path: "features/etf/510300.SH.json", kline_path: "klines/510300.SH.json", valuation_paths: { PE: null, PB: null, PS: null }, latest: { feature_date: "2026-12-25", return_20d: 0.03, return_60d: 0.04, volatility_20d: 0.12, return_20d_rank: 1, return_60d_rank: 1, amount_ma_20d: 1000000 } },
      { code: "159915.SZ", name: "创业板ETF", category_id: "broad", category_name: "创业板", category_parent_name: "宽基指数", scale: 80 },
    ],
    datasets: { market_daily: "analysis/market/daily.json", market_leaders_index: "market/daily_leaders/index.json", etf_latest: "analysis/etf/latest.json" },
  },
  "analysis/etf/latest.json": {
    schema_version: 1,
    dataset: "etf_latest",
    feature_date: "2026-12-25",
    universe: { etf_count: 2, membership_mode: "current_filtered_universe_not_point_in_time" },
    fields: ["code", "return_1d", "return_5d", "return_20d", "return_60d", "return_120d", "return_250d"],
    data: [["510300.SH", 0.01, 0.02, 0.03, 0.04, null, null], ["159915.SZ", -0.02, -0.01, 0.05, 0.06, null, null]],
  },
  "features/etf/510300.SH.json": {
    code: "510300.SH",
    index_code: "000300.SH",
    fields: ["date", "return_20d", "volatility_20d"],
    data: [["2026-12-23", 0.01, 0.1], ["2026-12-24", 0.02, 0.11], ["2026-12-25", 0.03, 0.12]],
  },
  "klines/510300.SH.json": {
    code: "510300.SH",
    adjustment: "前复权",
    fields: ["date", "open", "high", "low", "close", "volume", "amount"],
    data: [["2026-12-23", 3.8, 3.9, 3.7, 3.85, 1000, 1000000], ["2026-12-24", 3.85, 3.95, 3.8, 3.9, 1100, 1200000], ["2026-12-25", 3.9, 4, 3.88, 3.98, 1200, 1400000]],
  },
  "analysis/market/daily.json": {
    fields: ["date", "return_1d_count", "return_1d_advancers", "return_1d_decliners", "return_1d_unchanged", "return_1d_advancing_ratio", "return_1d_declining_ratio", "return_1d_unchanged_ratio", "return_1d_mean", "return_1d_median", "return_1d_p90", "return_1d_p10", "return_1d_max", "return_1d_min", "market_state"],
    data: [["2026-12-25", 2, 1, 1, 0, 0.5, 0.5, 0, 0.01, 0.005, 0.02, -0.01, 0.04, -0.02, "strong_normal_risk"]],
  },
  "market/daily_leaders/index.json": { schema_version: 1, years: { "2026": "market/daily_leaders/2026.json" } },
  "market/daily_leaders/2026.json": {
    schema_version: 1,
    dates: [{
      date: "2026-12-25", sample_count: 2,
      top: [{ code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", return_1d: 0.04, return_20d: 0.08 }],
      bottom: [{ code: "159915.SZ", name: "创业板ETF", category_id: "broad", category_name: "创业板", category_parent_name: "宽基指数", return_1d: -0.02, return_20d: -0.05 }],
      categories: [{ category_id: "broad", category_parent_name: "宽基指数", category_name: "沪深300", count: 2, advancers: 1, decliners: 1, mean_return_1d: 0.01, median_return_1d: 0.01 }],
    }],
  },
};

async function installFixtures(page) {
  await page.route("**/quant/data/**", async (route) => {
    const path = new URL(route.request().url()).pathname.split("/quant/data/")[1];
    const payload = fixtures[path];
    if (!payload) {
      await route.fulfill({ status: 404, body: "fixture not found" });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(payload) });
  });
}

try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await installFixtures(desktop);
  desktop.on("pageerror", error => pageErrors.push(error.message));
  desktop.on("response", response => {
    if (response.status() >= 400) failedRequests.push({ status: response.status(), url: response.url() });
  });

  const response = await desktop.goto(base, { waitUntil: "networkidle" });
  assert.equal(response?.status(), 200, "React migration entry must return HTTP 200");
  await desktop.getByText("市场宽度").waitFor();
  await desktop.getByLabel("交易日期").waitFor();
  await desktop.getByText("沪深300ETF").waitFor();
  await desktop.goto(`${base}#/etfs`, { waitUntil: "networkidle" });
  await desktop.getByText("特征日期 2026-12-25 · 全市场样本排名").waitFor();
  await desktop.getByRole("button", { name: /^20日$/ }).waitFor();
  await desktop.getByRole("link", { name: "沪深300ETF" }).click();
  await desktop.getByRole("heading", { name: "沪深300ETF" }).waitFor();
  await desktop.getByRole("img", { name: "前复权收盘价历史走势" }).waitFor();
  assert.equal(await desktop.getByRole("navigation", { name: "移动端底部导航" }).isVisible(), false,
    "mobile bottom navigation must stay hidden on desktop");

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await installFixtures(mobile);
  mobile.on("pageerror", error => pageErrors.push(error.message));
  mobile.on("response", response => {
    if (response.status() >= 400) failedRequests.push({ status: response.status(), url: response.url() });
  });
  await mobile.goto(base, { waitUntil: "networkidle" });
  await mobile.getByText("市场宽度").waitFor();
  assert.equal(await mobile.getByRole("navigation", { name: "移动端底部导航" }).isVisible(), true,
    "mobile bottom navigation must be visible on mobile");
  await mobile.getByRole("link", { name: "ETF" }).click();
  await mobile.getByText("特征日期 2026-12-25 · 全市场样本排名").waitFor();
  await mobile.getByText("沪深300ETF").waitFor();
  await mobile.getByRole("link", { name: "沪深300ETF" }).click();
  await mobile.getByRole("heading", { name: "沪深300ETF" }).waitFor();
  await mobile.getByRole("img", { name: "20 日收益率历史走势" }).waitFor();
  const dimensions = await mobile.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }));
  assert.ok(dimensions.document <= dimensions.viewport + 1,
    `mobile market overview must not overflow horizontally: ${JSON.stringify(dimensions)}`);

  assert.deepEqual(pageErrors, [], "React market overview must not raise uncaught browser errors");
  assert.deepEqual(failedRequests, [], "React market overview must not load failed resources");

  console.log(JSON.stringify({
    status: "success",
    url: base,
    viewports: ["1440x900", "390x844"],
    checks: ["market data loading", "market breadth", "leaders", "ETF route and table", "ETF detail route", "history charts", "mobile navigation", "horizontal overflow", "browser errors"],
  }, null, 2));
} finally {
  await browser.close();
}
