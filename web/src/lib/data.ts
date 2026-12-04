import type { CubeRow, Dataset, FilterKey, Filters, Tab } from '../types';
import { mean } from './format';

export function yearRange(f: Pick<Filters, 'from' | 'to'>): number[] {
  const ys: number[] = [];
  for (let y = f.from; y <= f.to; y++) ys.push(y);
  return ys;
}

const orgSelected = (f: Filters, org: number) => f.orgs.length === 0 || f.orgs.includes(org);

/** Cube rows that pass every filter. */
export function filterCube(d: Dataset, f: Filters): CubeRow[] {
  return d.cube.filter(([y, o, on, s, a]) =>
    y >= f.from && y <= f.to && orgSelected(f, o)
    && (f.onset === null || on === f.onset)
    && (f.sex === null || s === f.sex)
    && (f.age === null || a === f.age));
}

export interface YearStats {
  year: number;
  total: number;
  byOnset: number[];
  deaths30: number;
  known30: number;
}

export function yearly(d: Dataset, f: Filters): YearStats[] {
  const years = yearRange(f);
  const stats = years.map((year) => ({
    year, total: 0, byOnset: d.meta.onsets.map(() => 0), deaths30: 0, known30: 0,
  }));
  for (const [y, , on, , , n, d30, k30] of filterCube(d, f)) {
    const s = stats[y - f.from];
    s.total += n;
    s.byOnset[on] += n;
    // Null where the release has no 30-day outcomes: none counted.
    s.deaths30 += d30 ?? 0;
    s.known30 += k30 ?? 0;
  }
  return stats;
}

/** Isolate counts per year for each selected organism, most frequent first. */
export function byOrganism(d: Dataset, f: Filters): { org: number; counts: number[] }[] {
  const n = f.to - f.from + 1;
  const counts = new Map<number, number[]>();
  for (const [y, o, , , , c] of filterCube(d, f)) {
    if (!counts.has(o)) counts.set(o, new Array(n).fill(0));
    counts.get(o)![y - f.from] += c;
  }
  return [...counts.entries()]
    .map(([org, c]) => ({ org, counts: c }))
    .sort((a, b) => b.counts.reduce((s, x) => s + x, 0) - a.counts.reduce((s, x) => s + x, 0));
}

/** Rate per 100,000 residents of the whole population for that year. */
export function per100k(d: Dataset, year: number, count: number): number {
  const pop = d.population[String(year)];
  return pop ? (count / pop) * 1e5 : NaN;
}

/** True when no filter narrows the cohort, e.g. for counts only known for the whole cohort. */
export function isUnfiltered(d: Dataset, f: Filters): boolean {
  return f.from === d.meta.years[0] && f.to === d.meta.years[1]
    && f.orgs.length === 0 && f.onset === null && f.sex === null && f.age === null;
}

/** Least-squares slope of y on x, ignoring non-finite y; NaN with fewer than three points. */
export function slope(xs: number[], ys: number[]): number {
  const pts = xs.map((x, i) => [x, ys[i]]).filter(([, y]) => Number.isFinite(y));
  if (pts.length < 3) return NaN;
  const mx = mean(pts.map(([x]) => x));
  const my = mean(pts.map(([, y]) => y));
  const sxx = pts.reduce((a, [x]) => a + (x - mx) ** 2, 0);
  return pts.reduce((a, [x, y]) => a + (x - mx) * (y - my), 0) / sxx;
}

/**
 * Age-standardized incidence per organism over the period, as given in the
 * data (manuscript Figure 2), highest average first. Uses the period and
 * organism filters only; the rates cannot be split by onset, sex or age.
 * Empty when the data have no age-standardized table.
 */
export function ageStandardized(d: Dataset, f: Filters): { org: number; rates: number[] }[] {
  const n = f.to - f.from + 1;
  const by = new Map<number, number[]>();
  for (const [y, o, r] of d.ageStandardized ?? []) {
    if (y < f.from || y > f.to || !orgSelected(f, o)) continue;
    if (!by.has(o)) by.set(o, new Array(n).fill(NaN));
    by.get(o)![y - f.from] = r;
  }
  const avg = (rs: number[]) => mean(rs.filter(Number.isFinite));
  return [...by.entries()].map(([org, rates]) => ({ org, rates })).sort((a, b) => avg(b.rates) - avg(a.rates));
}

/**
 * Filters each tab shows. Organism rates are age-standardized (manuscript
 * Figure 2), so they cannot be split by onset, sex or age. The MIC table has
 * no organism, date or patient data, so the Resistance tab takes no filter.
 */
export const TAB_FILTERS: Record<Tab, FilterKey[]> = {
  overview: ['years', 'onset'],
  organisms: ['years', 'orgs'],
  // The age distributions cover the whole period, as in manuscript Figure 3.
  demographics: ['orgs'],
  resistance: [],
  mortality: ['years', 'orgs'],
  // The treatment tables come as given, without organism or period breakdown.
  treatment: [],
};

/** The filters with every one the tab does not show cleared, so nothing filters invisibly. */
export function scopeFilters(tab: Tab, f: Filters): Filters {
  const show = TAB_FILTERS[tab];
  return {
    from: f.from, to: f.to,
    orgs: show.includes('orgs') ? f.orgs : [],
    onset: show.includes('onset') ? f.onset : null,
    sex: show.includes('sex') ? f.sex : null,
    age: show.includes('age') ? f.age : null,
  };
}

export const MAX_AGE = 100;

/** Isolates by single year of age (index 0-100) per organism: overall and per sex index. */
export function ageCounts(d: Dataset, f: Filters): Map<number, { all: number[]; bySex: number[][] }> {
  const out = new Map<number, { all: number[]; bySex: number[][] }>();
  for (const [o, s, a, n] of d.ages ?? []) {
    if (!orgSelected(f, o)) continue;
    if (!out.has(o)) {
      out.set(o, { all: new Array(MAX_AGE + 1).fill(0), bySex: d.meta.sexes.map(() => new Array(MAX_AGE + 1).fill(0)) });
    }
    const c = out.get(o)!;
    c.all[a] += n;
    c.bySex[s][a] += n;
  }
  return out;
}

/** Median of a histogram by single year: the first age where half the isolates are reached. */
export function medianAge(counts: number[]): number {
  const total = counts.reduce((a, b) => a + b, 0);
  if (!total) return NaN;
  let run = 0;
  for (let a = 0; a < counts.length; a++) {
    run += counts[a];
    if (run * 2 > total) return a;
    if (run * 2 === total) {
      const next = counts.findIndex((c, i) => i > a && c > 0);
      return next < 0 ? a : (a + next) / 2;
    }
  }
  return counts.length - 1;
}

/** Gaussian-smoothed density (sums to 1) of a histogram by single year. */
export function density(counts: number[], bandwidth = 4): number[] {
  const total = counts.reduce((a, b) => a + b, 0);
  if (!total) return counts.map(() => 0);
  const k = Array.from({ length: Math.ceil(bandwidth * 3) * 2 + 1 }, (_, i) => {
    const x = i - Math.ceil(bandwidth * 3);
    return Math.exp(-(x * x) / (2 * bandwidth * bandwidth));
  });
  const half = (k.length - 1) / 2;
  const out = counts.map((_, i) => {
    let v = 0;
    let w = 0;
    k.forEach((kv, j) => {
      const src = i + j - half;
      if (src >= 0 && src < counts.length) { v += kv * counts[src]; w += kv; }
    });
    return v / w;
  });
  const sum = out.reduce((a, b) => a + b, 0);
  return out.map((v) => v / sum);
}

export interface AgeSexSeries {
  org: number;
  group: string;
  /** Rate per year of meta.years for each sex index; NaN where missing. */
  bySex: number[][];
}

/** Incidence by age group and sex as given (manuscript Figure 3C), for the selected organisms. */
export function ageSexSeries(d: Dataset, f: Filters): AgeSexSeries[] {
  const [y0, y1] = d.meta.years;
  const groups = d.meta.ageSexGroups ?? [];
  const map = new Map<string, AgeSexSeries>();
  for (const [y, o, g, s, r] of d.ageSexIncidence ?? []) {
    if (!orgSelected(f, o) || y < y0 || y > y1) continue;
    const key = `${o}:${g}`;
    if (!map.has(key)) {
      map.set(key, { org: o, group: groups[g], bySex: d.meta.sexes.map(() => new Array(y1 - y0 + 1).fill(NaN)) });
    }
    map.get(key)!.bySex[s][y - y0] = r;
  }
  return [...map.values()];
}
