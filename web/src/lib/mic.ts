/**
 * Grouping MICs for the distribution plot only; downloads keep the MICs as
 * reported.
 *
 * 1. Same dilution, different spelling: 0.032 and 0.031 are 0.03, 0.125 is
 *    0.12, and so on.
 * 2. Gradient-strip readings between two doubling dilutions are rounded up to
 *    the next dilution (0.75 -> 1, 1.5 -> 2, 48 -> 64), as when reading them
 *    against a doubling-dilution scale. Other series, such as
 *    trimethoprim-sulfamethoxazole's 10, 20, 40 ... 320, are left as they are.
 * 3. `>x` is `>=2x` and `<x` is `<=x/2` on a doubling scale.
 * 4. Neighbouring bars that each hold under `RARE` of the isolates are merged
 *    into one bar labelled with their range.
 */

export const RARE = 0.01;

/** Spellings of the same dilution, to one label. */
const SAME: Record<string, string> = {
  '0.0078': '0.008', '0.015': '0.016', '0.031': '0.03', '0.032': '0.03', '0.0312': '0.03',
  '0.0625': '0.06', '0.064': '0.06', '0.125': '0.12',
};
/** Gradient-strip readings between doubling dilutions, to the next dilution up. */
const UP: Record<string, string> = {
  '0.012': '0.016', '0.023': '0.03', '0.047': '0.06', '0.094': '0.12', '0.19': '0.25', '0.38': '0.5',
  '0.75': '1', '1.5': '2', '3': '4', '6': '8', '12': '16', '24': '32', '48': '64', '96': '128',
  '192': '256', '384': '512', '768': '1024',
};
/** Dilutions below 1 mg/L by power of two, as labelled above. */
const BELOW_ONE: Record<number, string> = {
  [-1]: '0.5', [-2]: '0.25', [-3]: '0.12', [-4]: '0.06', [-5]: '0.03', [-6]: '0.016', [-7]: '0.008',
  [-8]: '0.004', [-9]: '0.002',
};

const MIC_RE = /^(<=|>=|<|>|=)?([0-9]*\.?[0-9]+)$/;

function canonical(num: string): string {
  const n = String(Number(num));
  return SAME[n] ?? UP[n] ?? n;
}

/** The next dilution up or down from a label; only for powers of two, otherwise the value doubled or halved. */
function step(label: string, up: boolean): string {
  const v = Number(label);
  const k = Math.round(Math.log2(v));
  const onScale = Math.abs(Math.log2(v) - k) < 0.08;
  if (!onScale) return String(up ? v * 2 : v / 2);
  const next = k + (up ? 1 : -1);
  return next >= 0 ? String(2 ** next) : BELOW_ONE[next] ?? String(2 ** next);
}

export interface MicPoint {
  /** `<=`, `>=` or empty. */
  qualifier: '<=' | '>=' | '';
  value: string;
}

/** A reported MIC on the plot's scale. */
export function normalizeMic(label: string): MicPoint {
  const m = MIC_RE.exec(label.replace(/\s/g, ''));
  if (!m) return { qualifier: '', value: label };
  const [, q = '', num] = m;
  let value = canonical(num);
  if (q === '>') return { qualifier: '>=', value: step(value, true) };
  if (q === '<') return { qualifier: '<=', value: step(value, false) };
  if (q === '>=' || q === '<=') return { qualifier: q, value };
  // A plain value in between dilutions is read up; canonical() already did that.
  value = canonical(value);
  return { qualifier: '', value };
}

const RANK = { '<=': 0, '': 1, '>=': 2 } as const;
const order = (a: MicPoint, b: MicPoint) => Number(a.value) - Number(b.value) || RANK[a.qualifier] - RANK[b.qualifier];
const show = (p: MicPoint) => `${p.qualifier === '<=' ? '≤' : p.qualifier === '>=' ? '≥' : ''}${p.value}`;

export interface MicBar {
  label: string;
  count: number;
  /** The reported MICs in this bar, lowest first. */
  reported: string[];
}

/** Plot bars from a drug's reported distribution ([MIC label, isolates], any order). */
export function micBars(dist: [string, number][], rare = RARE): MicBar[] {
  const total = dist.reduce((a, [, n]) => a + n, 0);
  const points = new Map<string, { p: MicPoint; count: number; reported: string[] }>();
  for (const [label, n] of dist) {
    const p = normalizeMic(label);
    const key = `${p.qualifier}${p.value}`;
    const e = points.get(key) ?? { p, count: 0, reported: [] };
    e.count += n;
    e.reported.push(label);
    points.set(key, e);
  }
  const sorted = [...points.values()].sort((a, b) => order(a.p, b.p));

  const bars: MicBar[] = [];
  let run: typeof sorted = [];
  const flush = () => {
    if (!run.length) return;
    const first = show(run[0].p);
    const last = show(run[run.length - 1].p);
    bars.push({
      label: run.length === 1 ? first : `${first}–${last}`,
      count: run.reduce((a, e) => a + e.count, 0),
      reported: run.flatMap((e) => e.reported),
    });
    run = [];
  };
  for (const e of sorted) {
    if (total && e.count / total < rare) {
      run.push(e);
    } else {
      flush();
      bars.push({ label: show(e.p), count: e.count, reported: e.reported });
    }
  }
  flush();
  return bars;
}

/** A zone diameter bar: one reported millimetre, or a run of rare ones. */
export interface ZoneBar {
  label: string;
  count: number;
  /** The diameters (mm) in this bar, smallest first. */
  reported: number[];
}

/** No zone: the 6 mm disk itself. Always its own bar, as it reads resistant. */
export const NO_ZONE = 6;

/** Most bars a zone chart shows: more and their labels collide on a narrow phone. */
export const MAX_ZONE_BARS = 12;

/**
 * Plot bars from a drug's zone diameters ([mm, isolates], any order), as for
 * MICs: reported diameters only, and neighbouring ones that are each rare
 * merged into one bar labelled with their range. Rare starts at under `rare`
 * of the isolates, or a single isolate; while there are more than `max`
 * bars (small tables, where most diameters hold a few isolates) the bar is
 * raised, so diameters with fewer isolates are grouped first. The download
 * keeps every diameter as reported.
 */
export function zoneBars(dist: [number, number][], rare = RARE, max = MAX_ZONE_BARS): ZoneBar[] {
  const total = dist.reduce((a, [, n]) => a + n, 0);
  const sorted = dist.filter(([, n]) => n > 0).sort((a, b) => a[0] - b[0]);
  let cutoff = Math.max(rare * total, 2);
  let bars = groupRare(sorted, cutoff);
  // Each step groups at least one more diameter, until all but 6 mm are one bar.
  while (bars.length > max && cutoff <= total) {
    cutoff = Math.min(...sorted.filter(([mm, n]) => mm !== NO_ZONE && n >= cutoff).map(([, n]) => n)) + 1;
    bars = groupRare(sorted, cutoff);
  }
  return bars;
}

/** Bars with neighbouring diameters under `cutoff` isolates merged; 6 mm keeps its own. */
function groupRare(sorted: [number, number][], cutoff: number): ZoneBar[] {
  const bars: ZoneBar[] = [];
  let run: [number, number][] = [];
  const flush = () => {
    if (!run.length) return;
    const first = run[0][0];
    const last = run[run.length - 1][0];
    bars.push({
      label: first === last ? String(first) : `${first}–${last}`,
      count: run.reduce((a, [, n]) => a + n, 0),
      reported: run.map(([mm]) => mm),
    });
    run = [];
  };
  for (const [mm, n] of sorted) {
    if (mm !== NO_ZONE && n < cutoff) {
      run.push([mm, n]);
    } else {
      flush();
      bars.push({ label: String(mm), count: n, reported: [mm] });
    }
  }
  flush();
  return bars;
}

/** Whole-number axis for counts: about four steps of 1, 2 or 5 times a power of ten. */
export function countAxis(max: number): { top: number; ticks: number[] } {
  if (max <= 0) return { top: 1, ticks: [0, 1] };
  const raw = Math.max(1, max / 4);
  const pow = 10 ** Math.floor(Math.log10(raw));
  const unit = [1, 2, 5, 10].map((m) => m * pow).find((s) => s >= raw)!;
  const stepSize = Math.max(1, Math.round(unit));
  const top = Math.ceil(max / stepSize) * stepSize;
  const ticks: number[] = [];
  for (let v = 0; v <= top; v += stepSize) ticks.push(v);
  return { top, ticks };
}
