import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.FRONTEND_BASE_URL || "http://127.0.0.1:5174/quant/";
const browser = await chromium.launch({ headless: true });
const pageErrors = [];
const failedRequests = [];

try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  desktop.on("pageerror", error => pageErrors.push(error.message));
  desktop.on("response", response => {
    if (response.status() >= 400) failedRequests.push({ status: response.status(), url: response.url() });
  });

  const response = await desktop.goto(base, { waitUntil: "networkidle" });
  assert.equal(response?.status(), 200, "React migration entry must return HTTP 200");
  await desktop.getByRole("heading", { name: "前端重构工作台" }).waitFor();
  const navigation = desktop.getByRole("navigation", { name: "主导航" });
  for (const label of ["市场", "ETF", "研究", "回测"]) {
    await assert.doesNotReject(() => navigation.getByText(label).waitFor());
  }
  assert.equal(await desktop.getByRole("navigation", { name: "移动端底部导航" }).isVisible(), false,
    "mobile bottom navigation must stay hidden on desktop");
  assert.equal(await desktop.getByRole("button", { name: "主要操作" }).count(), 1,
    "primary shadcn-style button must render");

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  mobile.on("pageerror", error => pageErrors.push(error.message));
  mobile.on("response", response => {
    if (response.status() >= 400) failedRequests.push({ status: response.status(), url: response.url() });
  });
  await mobile.goto(base, { waitUntil: "networkidle" });
  await mobile.getByRole("heading", { name: "前端重构工作台" }).waitFor();
  assert.equal(await mobile.getByRole("navigation", { name: "移动端底部导航" }).isVisible(), true,
    "mobile bottom navigation must be visible on mobile");
  const dimensions = await mobile.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth,
  }));
  assert.ok(dimensions.document <= dimensions.viewport + 1,
    `mobile migration shell must not overflow horizontally: ${JSON.stringify(dimensions)}`);

  assert.deepEqual(pageErrors, [], "React migration entry must not raise uncaught browser errors");
  assert.deepEqual(failedRequests, [], "React migration entry must not load failed resources");

  console.log(JSON.stringify({
    status: "success",
    url: base,
    viewports: ["1440x900", "390x844"],
    checks: ["navigation", "responsive bottom navigation", "shadcn button", "horizontal overflow", "browser errors"],
  }, null, 2));
} finally {
  await browser.close();
}
