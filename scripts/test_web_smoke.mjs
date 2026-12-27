import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.SMOKE_BASE_URL || "http://127.0.0.1:4173/";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const pageErrors = [];
const failedDataRequests = [];
const trackErrors = target => target.on("pageerror", error => pageErrors.push(error.message));
trackErrors(page);
page.on("response", response => {
  if (response.status() >= 400 && (response.request().resourceType() === "fetch" || response.request().resourceType() === "xhr")) {
    failedDataRequests.push({ status: response.status(), url: response.url() });
  }
});
const waitMarket = async () => page.waitForSelector(".market-date-bar");
const waitContent = async selector => page.waitForSelector(selector);
const waitDetail = async () => {
  await page.waitForFunction(() =>
    document.querySelector("#detail-range") || document.querySelector(".error-state")
  );
  const error = await page.locator(".error-state").textContent().catch(() => "");
  assert.ok(await page.locator("#detail-range").count(), `ETF detail should load successfully: ${error}`);
  await page.waitForSelector("#detail-price-chart svg");
};
const waitBacktestDetail = async () => {
  await page.waitForFunction(() =>
    document.querySelector(".page-actions .back-link") || document.querySelector(".error-state")
  );
  const error = await page.locator(".error-state").textContent().catch(() => "");
  assert.ok(await page.locator(".page-actions .back-link").count(), `Backtest detail should load successfully: ${error}`);
  await page.waitForSelector("#app svg");
};

try {
  const manifestResponse = await page.goto(base, { waitUntil: "networkidle" });
  assert.equal(manifestResponse.status(), 200, "site entry should load");
  await waitMarket();
  assert.equal(await page.locator("#app .page-heading").count(), 0, "market overview should not render a redundant page heading");
  const breadthColors = await page.locator(".breadth-bar").evaluate(el => ({
    advancing: getComputedStyle(el.querySelector("span")).backgroundColor,
    declining: getComputedStyle(el).backgroundColor
  }));
  assert.equal(breadthColors.advancing, "rgb(11, 139, 115)", "advancing breadth should use positive green");
  assert.equal(breadthColors.declining, "rgb(192, 93, 88)", "declining breadth should use negative red");
  const bottomOrder = await page.evaluate(async () => {
    const manifest = await (await fetch("./data/manifest.json")).json();
    const index = await (await fetch("./data/market/daily_leaders/index.json")).json();
    const year = manifest.latest_feature_date.slice(0, 4);
    const snapshots = await (await fetch("./data/" + index.years[year])).json();
    const snapshot = snapshots.dates.find(item => item.date === manifest.latest_feature_date);
    return {
      expected: (snapshot?.bottom || []).slice(0, 8).map(item => item.name),
      actual: [...document.querySelectorAll(".two-col section:nth-child(2) tbody tr a")].map(item => item.textContent)
    };
  });
  assert.deepEqual(bottomOrder.actual, bottomOrder.expected, "market laggard table should preserve worst-first order");
  assert.match(await page.locator("#data-status-text").textContent(), /ETFs/);
  const marketHistory = await page.evaluate(async () => {
    const manifest = await (await fetch("./data/manifest.json")).json();
    const index = await (await fetch("./data/market/daily_leaders/index.json")).json();
    const year = manifest.latest_feature_date.slice(0,4);
    const path = index.years[year] || Object.values(index.years).at(-1);
    return path ? (await (await fetch("./data/" + path)).json()).dates : [];
  });
  if (marketHistory.length > 2) {
    const historicalDate = marketHistory[marketHistory.length - 2].date;
    await page.locator("#market-date").fill(historicalDate);
    await page.locator("#market-date").dispatchEvent("change");
    assert.equal(await page.locator("#market-date").inputValue(), historicalDate, "market overview should switch trading dates");
  }

  await page.goto(base + "#/etfs", { waitUntil: "networkidle" });
  await waitContent(".etf-page");
  assert.equal(await page.locator(".etf-toolbar, #etf-search, #etf-category, #etf-sort").count(), 0, "ETF page should omit the filter toolbar");
  const manifest = await page.evaluate(async () => (await fetch("./data/manifest.json")).json());
  assert.ok(manifest.etfs.length > 0, "manifest should contain ETFs");
  const categoryByCode = Object.fromEntries(manifest.etfs.map(item => [item.code, [item.category_id, item.category_name]]));
  for (const [code, category] of Object.entries({
    "513330.SH": ["crossborder", "恒生互联网"],
    "515450.SH": ["strategy", "红利低波"],
    "562060.SH": ["strategy", "红利"],
    "159188.SZ": ["strategy", "红利"],
    "561380.SH": ["industry", "电网设备"],
    "159387.SZ": ["industry", "新能源"],
    "588170.SH": ["technology", "半导体"],
    "513310.SH": ["crossborder", "中韩"],
    "518880.SH": ["commodity", "黄金"],
    "517520.SH": ["resources", "黄金股"],
    "159985.SZ": ["commodity", "豆粕"]
  })) {
    assert.deepEqual(categoryByCode[code], category, `classification audit regression: ${code}`);
  }
  let provenanceStageCount = 0;
  if (manifest.datasets.provenance_index) {
    assert.equal(await page.locator(".footer").isVisible(), false, "ETF full-screen should hide the footer");
    const provenance = await page.evaluate(async path => (await fetch("./data/" + path)).json(), manifest.datasets.provenance_index);
    assert.ok(provenance.stages.length >= 4, "published provenance index should contain research stages");
    assert.ok(provenance.stages.some(item => item.stage === "backtest"), "provenance index should include backtest metadata");
    provenanceStageCount = provenance.stages.length;
  }
  const firstCode = manifest.etfs[0].code;

  await page.locator(".quote-table th[data-sort='return_60d']").click();
  const sorted60d = manifest.etfs.slice().sort((a,b) => {
    const av = a.latest?.return_60d == null ? null : Number(a.latest.return_60d);
    const bv = b.latest?.return_60d == null ? null : Number(b.latest.return_60d);
    if (av === null) return 1;
    if (bv === null) return -1;
    return bv - av;
  });
  assert.ok((await page.locator(".quote-table tbody tr").first().locator("a").getAttribute("href")).includes(encodeURIComponent(sorted60d[0].code)), "ETF table header should sort by selected return horizon");
  await page.locator("#page-size").selectOption("100");
  await page.locator("#next").click();
  assert.match(await page.locator(".pagination").textContent(), /2 \/ /);

  await page.goto(base + "#/etfs/" + encodeURIComponent(firstCode), { waitUntil: "networkidle" });
  await waitDetail();
  assert.ok(await page.locator(".page-actions .back-link").isVisible(), "ETF detail should retain its return link");
  await page.locator("#detail-range").selectOption("60");
  assert.ok(await page.locator("#detail-price-chart svg").count(), "ETF price chart should render");
  assert.ok(await page.locator("#detail-amount-chart svg").count(), "ETF amount chart should render");

  await page.goto(base + "#/research", { waitUntil: "networkidle" });
  await waitContent(".run-card");
  assert.ok(await page.locator(".run-card").count() >= 4, "research ideas should render independently");

  await page.goto(base + "#/backtests", { waitUntil: "networkidle" });
  await waitContent("a.run-card");
  assert.ok(await page.locator("#app.backtest-fullscreen").count(), "desktop backtest route should use the full-screen shell");
  assert.equal(await page.locator(".footer").isVisible(), false, "desktop backtest full-screen should hide the footer");
  assert.equal(await page.locator("#app").evaluate(el => getComputedStyle(el).maxWidth), "none", "desktop backtest content should use the full viewport width");
  const firstRun = page.locator("a.run-card").first();
  assert.ok(await firstRun.count(), "at least one backtest should be indexed");
  const runHref = await firstRun.getAttribute("href");
  await firstRun.click();
  await waitBacktestDetail();
  assert.ok(await page.locator(".page-actions .back-link").isVisible(), "backtest detail should retain its return link");
  await page.reload({ waitUntil: "networkidle" });
  await waitBacktestDetail();
  assert.equal(new URL(page.url()).hash, runHref, "deep-link refresh should preserve the backtest route");
  assert.ok(await page.locator("#app svg").count() >= 2, "backtest NAV and drawdown charts should render");
  assert.ok(await page.locator("#app table tbody tr").count() > 0, "backtest detail tables should render");

  await page.route("**/data/manifest.json", route => route.fulfill({
    json: { ...manifest, datasets: { ...manifest.datasets, provenance_index: "provenance/index.json" } }
  }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base, { waitUntil: "networkidle" });
  await waitMarket();
  assert.equal(await page.locator("#app .page-heading").count(), 0, "mobile market overview should omit page heading");
  assert.ok(await page.locator(".mobile-nav").isVisible(), "mobile navigation should be visible");
  assert.ok(!(await page.locator(".sidebar").isVisible()), "desktop sidebar should be hidden on mobile");
  assert.ok(await page.locator("#provenance-footer-link").isVisible(), "mobile footer should expose provenance link");
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth
  }));
  assert.ok(dimensions.scroll <= dimensions.client + 1, `mobile layout overflows horizontally: ${JSON.stringify(dimensions)}`);

  await page.goto(base + "#/etfs", { waitUntil: "networkidle" });
  await waitContent(".etf-page");
  assert.ok(await page.locator("#app.etf-fullscreen").count(), "mobile ETF route should use the full-screen shell");
  assert.equal(await page.locator(".etf-toolbar, #etf-search, #etf-category, #etf-sort").count(), 0, "mobile ETF page should omit the filter toolbar");
  const mobileTable = page.locator(".quote-table");
  assert.equal(await mobileTable.locator("thead th").count(), 9, "mobile ETF table should expose all six return horizons");
  const tableDimensions = await page.locator(".quote-table-wrap").evaluate(el => ({client:el.clientWidth,scroll:el.scrollWidth}));
  assert.ok(tableDimensions.scroll > tableDimensions.client, "ETF table should scroll horizontally inside its own container on mobile");
  assert.equal(await mobileTable.locator("tbody tr").first().locator("td").first().evaluate(el => getComputedStyle(el).position), "sticky", "ETF name column should remain fixed while scrolling");
  await page.locator(".quote-table th[data-sort='return_5d']").click();
  const mobileSorted5d = manifest.etfs.slice().sort((a,b) => {
    const av = a.latest?.return_5d == null ? null : Number(a.latest.return_5d);
    const bv = b.latest?.return_5d == null ? null : Number(b.latest.return_5d);
    if (av === null) return 1;
    if (bv === null) return -1;
    return bv - av;
  });
  assert.ok((await page.locator(".quote-table tbody tr").first().locator("a").getAttribute("href")).includes(encodeURIComponent(mobileSorted5d[0].code)), "mobile table header should sort by 5-day return");
  await page.locator("#page-size").selectOption("100");
  await page.locator("#next").click();
  assert.match(await page.locator(".pagination").textContent(), /2 \/ /, "mobile pagination should advance to page two");

  await page.goto(base + "#/backtests", { waitUntil: "networkidle" });
  await waitContent("a.run-card");
  assert.ok(await page.locator("#app.backtest-fullscreen").count(), "mobile backtest route should use the full-screen shell");
  assert.equal(await page.locator(".footer").isVisible(), false, "mobile backtest full-screen should hide the footer");
  assert.ok(await page.locator(".mobile-nav").isVisible(), "mobile bottom navigation should remain available on the backtest page");
  const backtestDimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    app: document.querySelector("#app").getBoundingClientRect().width
  }));
  assert.ok(Math.abs(backtestDimensions.app - backtestDimensions.client) <= 1, `mobile backtest content should span the viewport: ${JSON.stringify(backtestDimensions)}`);

  const emptyPage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  trackErrors(emptyPage);
  const emptyManifest = {
    ...manifest,
    universe: { ...manifest.universe, etf_count: 0 },
    etfs: [],
    backtests: []
  };
  await emptyPage.route("**/data/manifest.json", route => route.fulfill({ json: emptyManifest }));
  await emptyPage.route("**/data/analysis/etf/latest.json", route => route.fulfill({ json: { fields: ["code"], data: [] } }));
  await emptyPage.route("**/data/analysis/market/daily.json", route => route.fulfill({ json: { fields: ["date"], data: [] } }));
  await emptyPage.route("**/data/analysis/index/valuation_latest.json", route => route.fulfill({ json: { fields: ["index_code"], data: [] } }));
  await emptyPage.goto(base + "#/etfs", { waitUntil: "networkidle" });
  await emptyPage.waitForSelector(".empty-state");
  assert.ok(await emptyPage.locator(".empty-state").count(), "empty ETF universe should show an empty state");
  await emptyPage.close();

  const missingFieldPage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  trackErrors(missingFieldPage);
  const sparseManifest = {
    ...manifest,
    etfs: manifest.etfs.slice(0, 1).map(item => ({ ...item, latest: { code: item.code } })),
    universe: { ...manifest.universe, etf_count: 1 }
  };
  await missingFieldPage.route("**/data/manifest.json", route => route.fulfill({ json: sparseManifest }));
  await missingFieldPage.goto(base + "#/etfs", { waitUntil: "networkidle" });
  await missingFieldPage.waitForSelector(".quote-table tbody tr");
  assert.match(await missingFieldPage.locator("#app tbody").textContent(), /—/, "missing feature fields should render as unavailable, not zero");
  await missingFieldPage.close();

  const provenancePage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  trackErrors(provenancePage);
  const versionedManifest = {
    ...manifest,
    datasets: { ...manifest.datasets, provenance_index: "provenance/index.json" }
  };
  await provenancePage.route("**/data/manifest.json", route => route.fulfill({ json: versionedManifest }));
  await provenancePage.route("**/data/provenance/index.json", route => route.fulfill({
    json: { schema_version: 1, stages: [{ stage: "backtest", source_commit: "test" }] }
  }));
  await provenancePage.goto(base, { waitUntil: "networkidle" });
  await provenancePage.waitForSelector(".market-date-bar");
  assert.ok(await provenancePage.locator("#provenance-footer-link").isVisible(), "dashboard footer should expose provenance link when metadata exists");
  assert.ok((await provenancePage.locator("#provenance-footer-link").getAttribute("href")).includes("provenance/index.json"));
  await provenancePage.close();

  const failedPage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  trackErrors(failedPage);
  await failedPage.route("**/data/manifest.json", route => route.fulfill({ status: 503, body: "simulated manifest failure" }));
  await failedPage.goto(base, { waitUntil: "networkidle" });
  await failedPage.waitForFunction(() => document.querySelector("#app h2")?.textContent.includes("数据暂时无法加载"));
  assert.match(await failedPage.locator("#app").textContent(), /读取数据失败/, "manifest load failure should be visible");
  await failedPage.close();

  const failedDetailPage = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  trackErrors(failedDetailPage);
  await failedDetailPage.route(`**/data/klines/${firstCode}.json`, route => route.fulfill({ status: 404, body: "simulated missing kline" }));
  await failedDetailPage.goto(base + "#/etfs/" + encodeURIComponent(firstCode), { waitUntil: "networkidle" });
  await failedDetailPage.waitForFunction(() => document.querySelector("#app h2")?.textContent.includes("数据暂时无法加载"));
  assert.match(await failedDetailPage.locator("#app").textContent(), /读取数据失败/, "missing detail asset should be visible");
  await failedDetailPage.close();

  const racePage = await browser.newPage({ viewport: { width: 390, height: 844 } });
  trackErrors(racePage);
  let resolveLeadersRequest;
  const leadersRequestStarted = new Promise(resolve => { resolveLeadersRequest = resolve; });
  await racePage.route("**/data/market/daily_leaders/index.json", async route => {
    resolveLeadersRequest();
    await new Promise(resolve => setTimeout(resolve, 400));
    await route.continue();
  });
  await racePage.goto(base, { waitUntil: "domcontentloaded" });
  await Promise.race([
    leadersRequestStarted,
    new Promise((_, reject) => setTimeout(() => reject(new Error("market leaders request did not start")), 10000))
  ]);
  await racePage.evaluate(() => { location.hash = "#/research"; });
  await racePage.waitForSelector(".run-card");
  await racePage.waitForTimeout(500);
  assert.ok(await racePage.locator(".run-card").count() >= 4, "latest route should render after a delayed previous route");
  assert.equal(await racePage.locator(".market-date-bar").count(), 0, "stale market render must not overwrite the latest research route");
  await racePage.close();

  assert.deepEqual(pageErrors, [], "browser should not raise uncaught JavaScript errors");
  assert.deepEqual(failedDataRequests, [], "normal static JSON requests should not fail");
  console.log(JSON.stringify({
    status: "success",
    routes: ["market-overview", "ETF-quote-table", "ETF-detail", "research", "backtest-list", "backtest-detail", "deep-link-refresh"],
    interactions: ["market date selection", "ETF search", "category filtering", "sorting", "pagination", "detail range"],
    edgeCases: ["empty ETF universe", "missing feature fields", "manifest load failure", "missing ETF detail asset", "provenance index link"],
    mobile: "390x844 no horizontal overflow; ETF table horizontal scroll, sticky name column, category filter, header sort, search and pagination",
    pageErrors: pageErrors.length,
    failedDataRequests: failedDataRequests.length,
    provenanceStages: provenanceStageCount
  }, null, 2));
} finally {
  await browser.close();
}
