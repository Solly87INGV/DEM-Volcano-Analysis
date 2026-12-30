// Numbers as they appear in the interface: two decimals from 1 up, three
// significant digits below, as in the tables of the article.
export function decimal(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  if (Math.abs(value) >= 100) return value.toFixed(1);
  if (Math.abs(value) >= 1) return value.toFixed(2);
  if (value === 0) return '0';
  return value.toPrecision(3);
}

export const metres = (value) =>
  value === null || value === undefined || !Number.isFinite(value) ? '—' : String(Math.round(value));
