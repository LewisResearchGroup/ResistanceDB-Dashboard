import type { Dataset, Filters, Metric, Tab } from '../types';

/**
 * Tabs shown in the tab bar and accepted from a link. The others (organisms,
 * demographics, mortality, treatment) are hidden for now but still built: add
 * one back here to show it again. Their data is listed in docs/data-requirements.md.
 */
/** The MIC downloads' licence and README (CC0), published beside them by make use-release. */
export const LICENCE_URL = `${import.meta.env.BASE_URL}data/mic/README_LICENCE.txt`;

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

/**
 * The drug list of the release that wrote `drug` as a position (2026-12-08,
 * commit 72c260f). Links now name the drug; a number from an older link is read
 * against this list so a bookmark still opens the drug it was made for.
 */
const NUMBERED_DRUGS = [
  'Amikacin', 'Amoxicillin-clavulanate', 'Ampicillin', 'Ampicillin-sulbactam', 'Azithromycin',
  'Aztreonam', 'Cefazolin', 'Cefepime', 'Cefiderocol', 'Cefixime', 'Cefotaxime', 'Cefoxitin',
  'Cefpodoxime', 'Ceftaroline', 'Ceftazidime', 'Ceftazidime-avibactam', 'Ceftobiprole',
  'Ceftolozane-tazobactam', 'Ceftriaxone', 'Cefuroxime', 'Cephalothin', 'Ciprofloxacin',
  'Clindamycin', 'Cloxacillin', 'Colistin', 'Daptomycin', 'Doxycycline', 'Ertapenem',
  'Erythromycin', 'Fosfomycin', 'Fusidic Acid', 'Gentamicin', 'Imipenem', 'Imipenem-relebactam',
  'Levofloxacin', 'Linezolid', 'Meropenem', 'Minocycline', 'Moxifloxacin', 'Mupirocin',
  'Nalidixic Acid', 'Nitrofurantoin', 'Norfloxacin', 'Penicillin', 'Piperacillin',
  'Piperacillin-tazobactam', 'Quinupristin-dalfopristin', 'Rifampin', 'Tetracycline',
  'Ticarcillin-clavulanate', 'Tigecycline', 'Tobramycin', 'Trimethoprim',
  'Trimethoprim-sulfamethoxazole', 'Vancomycin',
];

/** A drug's name in links: its download file without folder or extension (mic/fusidic-acid.csv -> fusidic-acid). */
export function drugKey(file: string): string {
  return file.replace(/^.*\//, '').replace(/\.csv$/, '');
}

/** Index into `drugs` for a link's `drug` value: a name, or a position in NUMBERED_DRUGS. */
function readDrug(v: string | null, drugs: { name: string; file: string }[]): number | null {
  if (v === null || v === '') return null;
  const byKey = drugs.findIndex((d) => drugKey(d.file) === v);
  if (byKey >= 0) return byKey;
  const n = int(v);
  const name = n !== null ? NUMBERED_DRUGS[n] : undefined;
  const byName = name === undefined ? -1 : drugs.findIndex((d) => d.name === name);
  return byName >= 0 ? byName : null;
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
    drug: readDrug(q.get('drug'), d.resistance?.drugs ?? []),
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
  const drug = v.drug === null ? undefined : d.resistance?.drugs[v.drug];
  if (drug) q.set('drug', drugKey(drug.file));
  const s = q.toString();
  return s ? `?${s}` : '';
}
