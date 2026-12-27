import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.SMOKE_BASE_URL || "https://xuxiaozhou03.github.io/quant/";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
const pageErrors = [];
const failedRequests = [];

page.on("pageerror", error => pageErrors.push(error.message));
page.on("response", response => {
  if (response.status() >= 400 && ["document", "script", "stylesheet", "fetch", "xhr"].includes(response.request().resourceType())) {
    failedRequests.push({ status: response.status(), url: response.url(), type: response.request().resourceType() });
  }
});

try {
  let loaded = false;
  let lastError = "";
  for (let attempt = 0; attempt < 6 && !loaded; attempt += 1) {
    pageErrors.length = 0;
    failedRequests.length = 0;
    try {
      const response = await page.goto(base, { waitUntil: "networkidle", timeout: 30000 });
      assert.equal(response?.status(), 200, "published homepage must return HTTP 200");
      await page.waitForFunction(() =>
        document.querySelector(".market-date-bar") || document.querySelector(".error-state"),
        null,
        { timeout: 20000 }
      );
      const errorText = await page.locator(".error-state").textContent().catch(() => "");
      assert.ok(await page.locator(".market-date-bar").count(), `homepage must render market overview; got: ${errorText}`);
      loaded = true;
    } catch (error) {
      lastError = error.message;
      if (attempt < 5) await new Promise(resolve => setTimeout(resolve, 10000));
    }
  }
  assert.ok(loaded, `published homepage did not become healthy: ${lastError}`);

  const assets = await page.evaluate(async () => {
    const manifestResponse = await fetch("./data/manifest.json", { cache: "no-store" });
    if (!manifestResponse.ok) throw new Error(`manifest HTTP ${manifestResponse.status}`);
    const manifest = await manifestResponse.json();
    const required = [
      manifest.datasets.etf_latest,
      manifest.datasets.market_daily,
      manifest.datasets.index_valuation_latest,
      manifest.datasets.market_leaders_index
    ].filter(Boolean);
    const checks = await Promise.all(required.map(async path => {
      const response = await fetch("./data/" + path, { cache: "no-store" });
      return { path, status: response.status, ok: response.ok };
    }));
    const indexPath = manifest.datasets.market_leaders_index;
    let yearPath = null;
    if (indexPath) {
      const indexResponse = await fetch("./data/" + indexPath, { cache: "no-store" });
      if (!indexResponse.ok) throw new Error(`market leaders index HTTP ${indexResponse.status}: ${indexPath}`);
      const index = await indexResponse.json();
      const year = String(manifest.latest_feature_date || "").slice(0, 4);
      yearPath = index.years?.[year] || null;
      if (yearPath) {
        const yearResponse = await fetch("./data/" + yearPath, { cache: "no-store" });
        checks.push({ path: yearPath, status: yearResponse.status, ok: yearResponse.ok });
      }
    }
    return {
      dataVersion: manifest.data_version,
      etfCount: manifest.universe?.etf_count,
      latestFeatureDate: manifest.latest_feature_date,
      checks,
      yearPath
    };
  });

  assert.ok(assets.etfCount > 0, "published manifest must contain ETFs");
  assert.ok(assets.checks.every(item => item.ok), `published data assets must all load: ${JSON.stringify(assets.checks)}`);
  assert.deepEqual(pageErrors, [], "published homepage must not raise uncaught JavaScript errors");
  assert.deepEqual(failedRequests, [], `published homepage must not have failed assets: ${JSON.stringify(failedRequests)}`);

  console.log(JSON.stringify({
    status: "success",
    url: base,
    viewport: "390x844",
    route: "market-overview",
    ...assets,
    pageErrors: pageErrors.length,
    failedRequests: failedRequests.length
  }, null, 2));
} finally {
  await browser.close();
}
