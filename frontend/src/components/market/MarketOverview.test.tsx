import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import MarketOverview from "./MarketOverview";

const manifest = { latest_feature_date: "2026-12-25", universe: { etf_count: 1 }, datasets: { market_daily: "daily.json", market_leaders_index: "index.json" } };
const daily = { fields: ["date", "return_1d_count", "return_1d_advancers", "return_1d_decliners", "return_1d_unchanged", "return_1d_advancing_ratio", "return_1d_declining_ratio", "return_1d_unchanged_ratio", "return_1d_mean", "return_1d_median", "return_1d_p90", "return_1d_p10", "return_1d_max", "return_1d_min", "market_state"], data: [
  ["2026-12-24", 1, 1, 0, 0, 1, 0, 0, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02, "strong_normal_risk"],
  ["2026-12-25", 1, 0, 1, 0, 0, 1, 0, -0.02, -0.02, -0.02, -0.02, -0.02, -0.02, "weak_normal_risk"],
] };
const index = { schema_version: 1, years: {} };

afterEach(() => vi.unstubAllGlobals());

describe("MarketOverview date navigation", () => {
  it("moves between trading dates and updates the selected snapshot", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.endsWith("/manifest.json") ? manifest : url.endsWith("/daily.json") ? daily : index;
      return new Response(JSON.stringify(payload), { status: 200 });
    }));
    render(<MarketOverview />);
    const dateInput = await screen.findByLabelText("交易日期");
    expect(dateInput).toHaveValue("2026-12-25");
    fireEvent.click(screen.getByRole("button", { name: "上一个交易日" }));
    await waitFor(() => expect(dateInput).toHaveValue("2026-12-24"));
    expect(screen.getByText("历史快照")).toBeInTheDocument();
  });

  it("keeps missing historical leaders as an explicit empty state", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const payload = url.endsWith("/manifest.json") ? manifest : url.endsWith("/daily.json") ? daily : index;
      return new Response(JSON.stringify(payload), { status: 200 });
    }));
    render(<MarketOverview />);
    expect(await screen.findAllByText("该日期暂无榜单数据")).toHaveLength(2);
  });
});
