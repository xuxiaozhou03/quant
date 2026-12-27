import { describe, expect, it } from "vitest";
import { calculateMarketBreadth, columnarToRows, groupByCategory, paginate, rankEtfs, sortRows } from "./market";

describe("columnarToRows", () => {
  it("converts column-oriented datasets without mutating the source", () => {
    const dataset = { fields: ["code", "return_1d"], data: [["510300.SH", 0.01], ["510500.SH", -0.02]] };
    expect(columnarToRows(dataset)).toEqual([
      { code: "510300.SH", return_1d: 0.01 },
      { code: "510500.SH", return_1d: -0.02 },
    ]);
    expect(dataset.data).toHaveLength(2);
  });

  it("returns an empty list for an empty dataset", () => {
    expect(columnarToRows({ fields: ["code"], data: [] })).toEqual([]);
  });
});

describe("calculateMarketBreadth", () => {
  it("counts advances, declines, unchanged and missing observations", () => {
    expect(calculateMarketBreadth([
      { return_1d: 0.01 }, { return_1d: -0.02 }, { return_1d: 0 }, { return_1d: null }, { return_1d: "bad" },
    ])).toEqual({ total: 5, valid: 3, advancers: 1, decliners: 1, unchanged: 1, advancingRatio: 1 / 3 });
  });

  it("supports another return horizon and empty input", () => {
    expect(calculateMarketBreadth([{ return_5d: 0.1 }, { return_5d: -0.1 }], "return_5d").advancingRatio).toBe(0.5);
    expect(calculateMarketBreadth([]).advancingRatio).toBeNull();
  });
});

describe("rankEtfs", () => {
  const rows = [
    { code: "A", return_20d: 0.1 },
    { code: "B", return_20d: -0.1 },
    { code: "C", return_20d: 0.1 },
    { code: "D", return_20d: null },
  ];

  it("ranks the full sample universe with stable ties and missing values last", () => {
    expect(rankEtfs(rows, "return_20d").map(({ code, rank }) => [code, rank])).toEqual([
      ["A", 1], ["C", 2], ["B", 3], ["D", null],
    ]);
  });

  it("supports ascending order without changing input", () => {
    expect(rankEtfs(rows, "return_20d", "asc").map(({ code }) => code)).toEqual(["B", "A", "C", "D"]);
    expect(rows[0]?.code).toBe("A");
  });
});

describe("sortRows", () => {
  const rows = [{ name: "乙", score: 2 }, { name: "甲", score: null }, { name: "丙", score: 1 }];

  it("sorts numeric values and keeps missing values at the end", () => {
    expect(sortRows(rows, "score", "asc").map((row) => row.name)).toEqual(["丙", "乙", "甲"]);
    expect(sortRows(rows, "score", "desc").map((row) => row.name)).toEqual(["乙", "丙", "甲"]);
  });

  it("sorts text values with stable order for equal values", () => {
    expect(sortRows([{ name: "乙" }, { name: "甲" }, { name: "甲" }], "name").map((row) => row.name)).toEqual(["甲", "甲", "乙"]);
  });
});

describe("paginate", () => {
  it("returns the requested page and clamps invalid page values", () => {
    const values = [1, 2, 3, 4, 5];
    expect(paginate(values, 2, 2)).toEqual({ items: [3, 4], page: 2, pageSize: 2, total: 5, totalPages: 3 });
    expect(paginate(values, 99, 2).items).toEqual([5]);
    expect(paginate(values, 0, 0)).toEqual({ items: [1], page: 1, pageSize: 1, total: 5, totalPages: 5 });
  });

  it("handles empty data and non-finite page sizes", () => {
    expect(paginate([], 3, Number.NaN)).toEqual({ items: [], page: 1, pageSize: 100, total: 0, totalPages: 0 });
  });
});

describe("groupByCategory", () => {
  it("groups ETF rows by their single category and supplies safe fallbacks", () => {
    expect(groupByCategory([
      { code: "A", category_id: "broad", category_name: "宽基" },
      { code: "B", category_id: "broad", category_name: "宽基" },
      { code: "C" },
    ])).toEqual([
      { id: "broad", name: "宽基", items: [{ code: "A", category_id: "broad", category_name: "宽基" }, { code: "B", category_id: "broad", category_name: "宽基" }] },
      { id: "other", name: "其他", items: [{ code: "C" }] },
    ]);
  });
});
