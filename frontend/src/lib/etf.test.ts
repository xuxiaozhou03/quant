import { describe, expect, it } from "vitest";
import { combineEtfRows } from "./etf";
import { paginate, rankEtfs, sortRows } from "./market";
import type { EtfLatestDataset, EtfManifestItem } from "./contracts";

const metadata: EtfManifestItem[] = [
  { code: "510300.SH", name: "沪深300ETF", category_id: "broad", category_name: "沪深300", category_parent_name: "宽基指数", scale: 100 },
  { code: "159915.SZ", name: "创业板ETF", category_id: "growth", category_name: "创业板", category_parent_name: "宽基指数", scale: 80 },
  { code: "518880.SH", name: "黄金ETF", category_id: "commodity", category_name: "黄金", category_parent_name: "商品", scale: 60 },
];

const latest = {
  schema_version: 1,
  dataset: "etf_latest",
  feature_date: "2026-12-25",
  universe: { etf_count: 3, membership_mode: "current_filtered_universe_not_point_in_time" },
  fields: ["code", "return_1d", "return_5d", "return_20d", "return_60d", "return_120d", "return_250d", "return_20d_rank"],
  data: [
    ["510300.SH", 0.01, 0.02, 0.03, 0.04, null, null, 1],
    ["159915.SZ", -0.02, -0.01, 0.05, 0.06, null, null, 2],
    ["518880.SH", null, 0.03, -0.01, 0.02, null, null, 3],
  ],
} as EtfLatestDataset;

describe("ETF list data", () => {
  it("joins latest features to the metadata universe by ETF code", () => {
    const rows = combineEtfRows(metadata, latest);
    expect(rows).toHaveLength(3);
    expect(rows[0]).toMatchObject({ code: "510300.SH", name: "沪深300ETF", category_id: "broad", return_1d: 0.01, return_20d_rank: 1 });
    expect(rows[1]).toMatchObject({ code: "159915.SZ", category_name: "创业板", return_1d: -0.02 });
  });

  it("preserves metadata when a feature row is absent", () => {
    const partial = { ...latest, data: latest.data.slice(0, 2), universe: { ...latest.universe, etf_count: 2 } };
    const rows = combineEtfRows(metadata, partial);
    expect(rows[2]).toMatchObject({ code: "518880.SH", name: "黄金ETF", category_name: "黄金" });
    expect(rows[2]?.return_1d).toBeUndefined();
  });

  it("uses stable sort, global rank, and requested page size", () => {
    const rows = combineEtfRows(metadata, latest);
    expect(sortRows(rows, "return_20d", "desc").map((row) => row.code)).toEqual(["159915.SZ", "510300.SH", "518880.SH"]);
    expect(rankEtfs(rows, "return_20d").map((row) => [row.code, row.rank])).toEqual([["159915.SZ", 1], ["510300.SH", 2], ["518880.SH", null]]);
    expect(paginate(rows, 2, 2).items.map((row) => row.code)).toEqual(["518880.SH"]);
  });
});
