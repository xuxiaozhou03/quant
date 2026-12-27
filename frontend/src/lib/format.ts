export function toFiniteNumber(value: unknown): number | null {
  if (value === null || value === undefined) return null;
  if (typeof value === "string" && value.trim() === "") return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatPercent(value: unknown, digits = 2): string {
  const parsed = toFiniteNumber(value);
  if (parsed === null) return "—";
  return `${(parsed * 100).toFixed(digits)}%`;
}

export function formatNumber(value: unknown, digits = 2): string {
  const parsed = toFiniteNumber(value);
  if (parsed === null) return "—";
  return new Intl.NumberFormat("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(parsed);
}

export function formatMoney(value: unknown): string {
  const parsed = toFiniteNumber(value);
  if (parsed === null) return "—";
  if (parsed >= 1e8) return `${(parsed / 1e8).toFixed(2)} 亿`;
  if (parsed >= 1e4) return `${(parsed / 1e4).toFixed(1)} 万`;
  return formatNumber(parsed, 0);
}
