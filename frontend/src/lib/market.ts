import { toFiniteNumber } from "./format";

export type DataRow = Record<string, unknown>;

export interface MarketBreadth {
  total: number;
  valid: number;
  advancers: number;
  decliners: number;
  unchanged: number;
  advancingRatio: number | null;
}

export interface PageResult<T> {
  items: T[];
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
}

export function columnarToRows(dataset: { fields: string[]; data: unknown[][] }): DataRow[] {
  return dataset.data.map((values) =>
    Object.fromEntries(dataset.fields.map((field, index) => [field, values[index]])),
  );
}

export function calculateMarketBreadth(rows: DataRow[], metric = "return_1d"): MarketBreadth {
  let valid = 0;
  let advancers = 0;
  let decliners = 0;
  let unchanged = 0;
  for (const row of rows) {
    const value = toFiniteNumber(row[metric]);
    if (value === null) continue;
    valid += 1;
    if (value > 0) advancers += 1;
    else if (value < 0) decliners += 1;
    else unchanged += 1;
  }
  return {
    total: rows.length,
    valid,
    advancers,
    decliners,
    unchanged,
    advancingRatio: valid === 0 ? null : advancers / valid,
  };
}

export function rankEtfs<T extends DataRow & { code: string }>(
  rows: T[],
  metric: string,
  direction: "asc" | "desc" = "desc",
): Array<T & { rank: number | null }> {
  const sign = direction === "asc" ? 1 : -1;
  return rows
    .map((row, index) => ({ row, index, value: toFiniteNumber(row[metric]) }))
    .sort((a, b) => {
      if (a.value === null && b.value !== null) return 1;
      if (a.value !== null && b.value === null) return -1;
      if (a.value !== null && b.value !== null && a.value !== b.value) return (a.value - b.value) * sign;
      return a.index - b.index;
    })
    .map(({ row, value }, index, sorted) => ({
      ...row,
      rank: value === null ? null : index + 1,
    }));
}

export function sortRows<T extends DataRow>(rows: T[], key: string, direction: "asc" | "desc" = "asc"): T[] {
  const sign = direction === "asc" ? 1 : -1;
  return rows
    .map((row, index) => ({ row, index, value: row[key] }))
    .sort((a, b) => {
      const left = toFiniteNumber(a.value);
      const right = toFiniteNumber(b.value);
      if (left !== null && right !== null) {
        if (left !== right) return (left - right) * sign;
      } else if (left !== null) return -1;
      else if (right !== null) return 1;
      else {
        const leftText = a.value == null ? "" : String(a.value);
        const rightText = b.value == null ? "" : String(b.value);
        const compared = leftText.localeCompare(rightText, "zh-CN");
        if (compared !== 0) return compared * sign;
      }
      return a.index - b.index;
    })
    .map(({ row }) => row);
}

export function paginate<T>(items: T[], requestedPage = 1, requestedPageSize = 100): PageResult<T> {
  const pageSize = Number.isFinite(requestedPageSize) ? Math.max(1, Math.floor(requestedPageSize)) : 100;
  const total = items.length;
  const totalPages = Math.ceil(total / pageSize);
  const page = totalPages === 0 ? 1 : Math.min(totalPages, Math.max(1, Math.floor(requestedPage) || 1));
  const start = (page - 1) * pageSize;
  return { items: items.slice(start, start + pageSize), page, pageSize, total, totalPages };
}

export function groupByCategory<T extends DataRow>(rows: T[]): Array<{ id: string; name: string; items: T[] }> {
  const groups = new Map<string, { id: string; name: string; items: T[] }>();
  for (const row of rows) {
    const id = String(row.category_id ?? "other");
    const name = String(row.category_name ?? "其他");
    const existing = groups.get(id);
    if (existing) existing.items.push(row);
    else groups.set(id, { id, name, items: [row] });
  }
  return [...groups.values()];
}
