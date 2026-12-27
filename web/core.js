export const esc = value => String(value == null ? "" : value).replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[char]));

export const number = value => value == null || !Number.isFinite(Number(value)) ? null : Number(value);
export const pct = value => number(value) == null ? "—" : (Number(value) * 100).toFixed(2) + "%";
export const fmt = (value, digits = 2) => number(value) == null ? "—" : Number(value).toLocaleString("zh-CN", {
  minimumFractionDigits: digits,
  maximumFractionDigits: digits
});
export const integer = value => number(value) == null ? "—" : Math.round(Number(value)).toLocaleString("zh-CN");
export const money = value => {
  const amount = number(value);
  return amount == null ? "—" : amount >= 1e8 ? (amount / 1e8).toFixed(2) + " 亿" : amount >= 1e4 ? (amount / 1e4).toFixed(1) + " 万" : fmt(amount, 0);
};
export const date = value => value ? String(value).slice(0, 10) : "—";
export const cls = value => number(value) == null ? "neutral" : Number(value) > 0 ? "positive" : Number(value) < 0 ? "negative" : "neutral";
export const p = value => '<span class="' + cls(value) + '">' + pct(value) + "</span>";
export const rows = value => (value?.data || []).map(item => Object.fromEntries((value.fields || []).map((key, index) => [key, item[index]])));
