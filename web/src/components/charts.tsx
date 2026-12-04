import type { CSSProperties, ReactNode } from 'react';

/** A tick on a 0-1 axis: x from the left, y from the bottom. */
export interface Tick {
  label: string;
  frac: number;
}

/** Charts draw in a 1000×300 box stretched to the container; lines keep their width. */
export const W = 1000;
export const H = 300;

export const xAt = (i: number, n: number) => (n <= 1 ? W / 2 : (i / (n - 1)) * W);

/**
 * Where a hover tooltip goes for a point `frac` (0-1) across the chart: beside
 * the point, on the side with more room, and never wider than that room, so on
 * a narrow screen its text wraps instead of running off the side.
 */
export function tooltipAt(frac: number, gap = 12): CSSProperties {
  const right = frac <= 0.5;
  return {
    left: `${frac * 100}%`,
    transform: `translateX(${right ? `${gap}px` : `calc(-100% - ${gap}px)`})`,
    maxWidth: `calc(${(right ? 1 - frac : frac) * 100}% - ${gap}px)`,
  };
}

/** An SVG path through the points, breaking the line wherever a value is null. */
export function linePath(values: (number | null)[], y: (v: number) => number): string {
  let d = '';
  let pen = false;
  values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) { pen = false; return; }
    d += `${pen ? 'L' : 'M'}${xAt(i, values.length).toFixed(1)},${y(v).toFixed(1)} `;
    pen = true;
  });
  return d.trim();
}

/** Year labels, thinned so at most about nine show. */
export function yearTicks(years: number[]): Tick[] {
  const step = Math.max(1, Math.ceil(years.length / 9));
  return years
    .map((y, i) => ({ label: String(y), frac: years.length <= 1 ? 0.5 : i / (years.length - 1), i }))
    .filter((t) => t.i % step === 0 || years.length <= 1)
    .map(({ label, frac }) => ({ label, frac }));
}

interface FrameProps {
  height: number;
  label: string;
  yTicks: Tick[];
  xTicks: Tick[];
  children: ReactNode;
  overlay?: ReactNode;
  /** Category labels set vertically, reading upwards, so many of them fit side by side. */
  verticalX?: boolean;
}

export function ChartFrame({ height, label, yTicks, xTicks, children, overlay, verticalX = false }: FrameProps) {
  const grid = yTicks.filter((t) => t.frac > 0)
    .map((t) => `M0,${(H - t.frac * H).toFixed(1)} L${W},${(H - t.frac * H).toFixed(1)}`).join(' ');
  return (
    <div className="chart" style={{ height }}>
      <svg className="chart-svg" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={label}>
        <path d={grid} className="chart-grid" />
        {children}
        <path d={`M0,${H} L${W},${H}`} className="chart-axis" />
      </svg>
      {yTicks.map((t) => (
        <div key={`y${t.label}`} className="tick tick-y" style={{ top: `${(1 - t.frac) * 100}%` }}>{t.label}</div>
      ))}
      {xTicks.map((t, i) => (
        <div key={`x${t.label}`} className={`tick tick-x${verticalX ? ' tick-x-vertical' : i % 2 ? ' tick-alt' : ''}`}
          style={{ left: `${t.frac * 100}%` }}>
          {t.label}
        </div>
      ))}
      {overlay}
    </div>
  );
}

/** Small trend line scaled to its own range. */
/** `domain` fixes the vertical scale, so a flat series reads as flat rather than as noise. */
export function Spark({ values, area = false, className, domain }: {
  values: number[]; area?: boolean; className?: string; domain?: [number, number];
}) {
  const finite = values.filter(Number.isFinite);
  if (finite.length < 2) return <svg className={className} aria-hidden="true" />;
  const lo = domain ? domain[0] : Math.min(...finite);
  const span = (domain ? domain[1] : Math.max(...finite)) - lo || 1;
  const pts = values.map((v, i) => (Number.isFinite(v)
    ? `${((i / (values.length - 1)) * 100).toFixed(1)},${(30 - ((v - lo) / span) * 28).toFixed(1)}` : null));
  // Missing years break the line instead of producing an invalid path.
  const line = pts.map((p, i) => (p === null ? '' : `${i && pts[i - 1] !== null ? 'L' : 'M'}${p}`)).join(' ');
  const solid = pts.every((p) => p !== null);
  return (
    <svg className={className} viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true">
      {area && solid && <path className="spark-area" d={`M0,32 L${pts.join(' L')} L100,32 Z`} />}
      <path className="spark-line" d={line} />
    </svg>
  );
}
