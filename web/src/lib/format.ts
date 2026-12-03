/** Whole numbers with separators at 100 and above, else one decimal. */
export function fmt(v: number): string {
  if (!Number.isFinite(v)) return '-';
  return Math.abs(v) >= 100 || Number.isInteger(v)
    ? Math.round(v).toLocaleString('en-CA')
    : v.toFixed(1);
}

export function pct(fraction: number, digits = 0): string {
  return Number.isFinite(fraction) ? `${(fraction * 100).toFixed(digits)}%` : '-';
}

/** "+12%" or "-8%". */
export function signed(v: number, suffix = '%'): string {
  if (!Number.isFinite(v)) return '-';
  return `${v >= 0 ? '+' : '-'}${Math.abs(Math.round(v))}${suffix}`;
}

export function mean(values: number[]): number {
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : NaN;
}

/** A round axis maximum at or above `v` that divides cleanly into quarters. */
export function niceMax(v: number): number {
  if (!(v > 0)) return 1;
  const e = 10 ** Math.floor(Math.log10(v));
  for (const s of [1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10]) {
    if (s * e >= v) return s * e;
  }
  return 10 * e;
}
