import { describe, expect, it } from "vitest";
import { ColumnarDatasetSchema, ManifestSchema } from "./contracts";

describe("ManifestSchema", () => {
  const validManifest = {
    latest_feature_date: "2026-12-25",
    universe: { etf_count: 2 },
    etfs: [
      { code: "510300.SH", name: "沪深300ETF" },
      { code: "510500.SH", name: "中证500ETF" },
    ],
    datasets: { etf_latest: "analysis/etf/latest.json", optional: null },
  };

  it("accepts a valid manifest and preserves forward-compatible fields", () => {
    const parsed = ManifestSchema.parse({ ...validManifest, schema_version: 2 });
    expect(parsed.etfs).toHaveLength(2);
  });

  it("rejects malformed and impossible calendar dates", () => {
    expect(ManifestSchema.safeParse({
      ...validManifest,
      latest_feature_date: "2026/12/25",
    }).success).toBe(false);
    expect(ManifestSchema.safeParse({
      ...validManifest,
      latest_feature_date: "2026-02-30",
    }).success).toBe(false);
  });

  it("rejects negative counts", () => {
    expect(ManifestSchema.safeParse({
      ...validManifest,
      universe: { etf_count: -1 },
    }).success).toBe(false);
  });

  it("rejects duplicate ETF codes", () => {
    const result = ManifestSchema.safeParse({
      ...validManifest,
      etfs: [...validManifest.etfs, validManifest.etfs[0]],
      universe: { etf_count: 3 },
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues.some(issue => issue.message.includes("ETF 代码重复"))).toBe(true);
    }
  });

  it("rejects ETF count mismatches", () => {
    expect(ManifestSchema.safeParse({
      ...validManifest,
      universe: { etf_count: 3 },
    }).success).toBe(false);
  });

  it("allows manifests without the optional ETF detail list", () => {
    const summary = { ...validManifest };
    delete (summary as { etfs?: typeof validManifest.etfs }).etfs;
    expect(ManifestSchema.safeParse(summary).success).toBe(true);
  });
});

describe("ColumnarDatasetSchema", () => {
  it("accepts a well-formed columnar dataset", () => {
    expect(ColumnarDatasetSchema.safeParse({
      fields: ["date", "return_1d"],
      data: [["2026-12-25", 0.01], ["2026-12-26", -0.02]],
    }).success).toBe(true);
  });

  it("rejects rows whose widths do not match fields", () => {
    const result = ColumnarDatasetSchema.safeParse({
      fields: ["date", "return_1d"],
      data: [["2026-12-25"], ["2026-12-26", 0.01, "extra"]],
    });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.issues).toHaveLength(2);
  });

  it("rejects duplicate field names", () => {
    expect(ColumnarDatasetSchema.safeParse({
      fields: ["date", "date"],
      data: [["2026-12-25", "2026-12-26"]],
    }).success).toBe(false);
  });
});
