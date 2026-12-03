import type { Dataset, Filters, Metric, Tab } from '../types';

/**
 * Tabs shown in the tab bar and accepted from a link. The others (organisms,
 * demographics, mortality, treatment) are hidden for now but still built: add
 * one back here to show it again. Their data is listed in docs/data-requirements.md.
 */
export const VISIBLE_TABS: Tab[] = ['overview', 'resistance'];

export interface ViewState {
  tab: Tab;
  metric: Metric;
  filters: Filters;
  /** Index into `resistance.drugs` of the drug shown in the MIC distribution. */
  drug: number | null;
}

function int(v: string | null): number | null {
  if (v === null || v === '') return null;
  const n = Number(v);
  return Number.isInteger(n) ? n : null;
}

function inRange(v: number | null, length: number): number | null {
  return v !== null && v >= 0 && v < length ? v : null;
}

/** Read the view from the query string, ignoring anything invalid. */
export function readView(d: Dataset, search: string): ViewState {
  const q = new URLSearchParams(search);
  const [min, max] = d.meta.years;
  const clampYear = (v: number | null, fallback: number) =>
    v === null ? fallback : Math.min(max, Math.max(min, v));
  let from = clampYear(int(q.get('from')), min);
  let to = clampYear(int(q.get('to')), max);
  if (from > to) [from, to] = [to, from];
  const orgs = (q.get('org') ?? '').split(',').map(int)
    .filter((o): o is number => inRange(o, d.meta.organisms.length) !== null);
  return {
    tab: VISIBLE_TABS.find((t) => t === q.get('tab')) ?? 'overview',
    // Per 100,000 ('incidence') is off for now, so counts are the default.
    metric: q.get('m') === 'share' ? 'share' : 'count',
    filters: {
      from, to, orgs: [...new Set(orgs)].sort((a, b) => a - b),
      onset: inRange(int(q.get('onset')), d.meta.onsets.length),
      sex: inRange(int(q.get('sex')), d.meta.sexes.length),
      age: inRange(int(q.get('age')), d.meta.ageBands.length),
    },
    drug: inRange(int(q.get('drug')), d.resistance?.drugs.length ?? 0),
  };
}

/** Query string for the view; defaults are left out to keep links short. */
export function writeView(d: Dataset, v: ViewState): string {
  const q = new URLSearchParams();
  const f = v.filters;
  if (v.tab !== 'overview') q.set('tab', v.tab);
  if (v.metric !== 'count') q.set('m', v.metric);
  if (f.from !== d.meta.years[0]) q.set('from', String(f.from));
  if (f.to !== d.meta.years[1]) q.set('to', String(f.to));
  if (f.orgs.length) q.set('org', f.orgs.join(','));
  if (f.onset !== null) q.set('onset', String(f.onset));
  if (f.sex !== null) q.set('sex', String(f.sex));
  if (f.age !== null) q.set('age', String(f.age));
  if (v.drug !== null) q.set('drug', String(v.drug));
  const s = q.toString();
  return s ? `?${s}` : '';
}
