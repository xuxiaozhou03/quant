import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.SMOKE_BASE_URL || "http://127.0.0.1:4173/";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const pageErrors = [];
const failedDataRequests = [];
page.on("pageerror", error => pageErrors.push(error.message));
page.on("response", response => {
  if (response.status() >= 400 && (response.request().resourceType() === "fetch" || response.request().resourceType() === "xhr")) {
    failedDataRequests.push({ status: response.status(), url: response.url() });
  }
});
const heading = () => page.locator("#app h1").first();
const waitHeading = async expected => {
  await page.waitForFunction(value => document.querySelector("#app h1")?.textContent.includes(value), expected);
};
const waitDetail = async () => {
  await page.waitForFunction(() => document.querySelector("#app h1") && !document.querySelector("#app .loading-state"));
};

try {
  const manifestResponse = await page.goto(base, { waitUntil: "networkidle" });
  assert.equal(manifestResponse.status(), 200, "site entry should load");
  await waitHeading("市场总览");
  assert.match(await heading().textContent(), /市场总览/);
  assert.match(await page.locator("#data-status-text").textContent(), /ETFs/);

  await page.locator('a[href="#/etfs"]').first().click();
  await waitHeading("ETF 市场");
  assert.match(await heading().textContent(), /ETF 市场/);
  const manifest = await page.evaluate(async () => (await fetch("./data/manifest.json")).json());
  assert.ok(manifest.etfs.length > 0, "manifest should contain ETFs");
  const firstCode = manifest.etfs[0].code;

  const search = page.locator("#etf-search");
  await search.fill(firstCode);
  assert.equal(await page.locator("#app tbody tr").count(), 1, "ETF search should filter to the matching code");
  await search.fill("");
  await page.locator("#etf-sort").selectOption("return_60d");
  await page.locator("#sort-dir").click();
  await page.locator("#page-size").selectOption("100");
  await page.locator("#next").click();
  assert.match(await page.locator(".pagination").textContent(), /2 \/ /);

  await page.goto(base + "#/etfs/" + encodeURIComponent(firstCode), { waitUntil: "networkidle" });
  await waitDetail();
  assert.ok((await heading().textContent()).length > 0, "ETF detail heading should render");
  await page.locator("#detail-range").selectOption("60");
  assert.ok(await page.locator("#detail-price-chart svg").count(), "ETF price chart should render");
  assert.ok(await page.locator("#detail-amount-chart svg").count(), "ETF amount chart should render");

  await page.goto(base + "#/analysis", { waitUntil: "networkidle" });
  await waitHeading("市场分析");
  assert.match(await heading().textContent(), /市场分析/);
  await page.locator("#analysis-start").fill("2024-01-02");
  await page.locator("#analysis-end").fill("2025-12-31");
  await page.locator("#analysis-reset").click();
  assert.ok(await page.locator("#app table tbody tr").count() > 0, "analysis tables should render");

  await page.goto(base + "#/backtests", { waitUntil: "networkidle" });
  await waitHeading("回测与组合");
  assert.match(await heading().textContent(), /回测与组合/);
  const firstRun = page.locator("a.run-card").first();
  assert.ok(await firstRun.count(), "at least one backtest should be indexed");
  const runHref = await firstRun.getAttribute("href");
  await firstRun.click();
  await waitDetail();
  assert.ok((await heading().textContent()).length > 0, "backtest detail should render");
  await page.reload({ waitUntil: "networkidle" });
  await waitDetail();
  assert.equal(new URL(page.url()).hash, runHref, "deep-link refresh should preserve the backtest route");
  assert.ok(await page.locator("#app svg").count() >= 2, "backtest NAV and drawdown charts should render");
  assert.ok(await page.locator("#app table tbody tr").count() > 0, "backtest detail tables should render");

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base, { waitUntil: "networkidle" });
  await waitHeading("市场总览");
  assert.ok(await page.locator(".mobile-nav").isVisible(), "mobile navigation should be visible");
  assert.ok(!(await page.locator(".sidebar").isVisible()), "desktop sidebar should be hidden on mobile");
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth
  }));
  assert.ok(dimensions.scroll <= dimensions.client + 1, `mobile layout overflows horizontally: ${JSON.stringify(dimensions)}`);

  assert.deepEqual(pageErrors, [], "browser should not raise uncaught JavaScript errors");
  assert.deepEqual(failedDataRequests, [], "static JSON requests should not fail");
  console.log(JSON.stringify({
    status: "success",
    routes: ["overview", "etf-list", "etf-detail", "analysis", "backtest-list", "backtest-detail", "deep-link-refresh"],
    interactions: ["ETF search", "sorting", "pagination", "detail range", "analysis date range"],
    mobile: "390x844 no horizontal overflow",
    pageErrors: pageErrors.length,
    failedDataRequests: failedDataRequests.length
  }, null, 2));
} finally {
  await browser.close();
}
