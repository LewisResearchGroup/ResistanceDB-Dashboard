export interface OrgMeta {
  name: string;
  short: string;
  group: string;
  italic: boolean;
}

/** One drug of the organism-free MIC table (pipeline/resistance.py). */
export interface MicDrug {
  name: string;
  abbr: string;
  /** Isolates with an MIC for this drug. */
  tested: number;
  /** The drug's download (isolate_id and MIC), relative to the data folder. */
  file: string;
  /** [MIC label as reported, isolates], lowest to highest. */
  dist: [string, number][];
}

/** The summary file written by `pipeline/aggregate.py`. */
export interface Dataset {
  meta: {
    generated: string;
    synthetic: boolean;
    years: [number, number];
    organisms: OrgMeta[];
    groups: string[];
    onsets: string[];
    sexes: string[];
    ageBands: string[];
    /** Age groups used by `ageSexIncidence`. */
    ageSexGroups?: string[];
    /** Counts after each cohort step (manuscript Figure S1), from pipeline/cohort.py. */
    cohort?: Record<string, number>;
  };
  population: Record<string, number>;
  /** [year, org, onset, sex, age band, isolates, 30-day deaths, known 30-day outcome] */
  cube: number[][];
  /** [year, month 1-12, org, isolates] */
  season: number[][];
  /**
   * MIC summaries from the separate MIC table: one row per isolate, its
   * de-identified isolate_id and MICs only, no organism, interpretation or
   * date. Null when not supplied.
   */
  resistance?: {
    /** True when the MIC table is synthetic (independent of `meta.synthetic`, which is the cohort's). */
    synthetic: boolean;
    isolates: number;
    /** Median number of drugs with an MIC per isolate. */
    medianTested: number;
    drugs: MicDrug[];
  } | null;
  /** [year, org, age-standardized incidence per 100,000], as given (manuscript Figure 2). */
  ageStandardized?: number[][];
  /** [org, sex, age in years (100 = 100 or older), isolates], whole period. */
  ages?: number[][];
  /** [year, org, age group (meta.ageSexGroups), sex, incidence per 100,000], as given (manuscript Figure 3C). */
  ageSexIncidence?: number[][];
  /** Treatment tables as given (manuscript Figure 6A-B); null when not supplied. */
  treatment?: {
    categories?: string[];
    /** [day, category, patients] */
    byDay?: number[][];
    groups?: string[];
    outcomes?: string[];
    /** [group, outcome, percent] */
    first72h?: number[][];
  } | null;
}

/** Category filters hold an index into the matching `meta` list, or null for all. */
export interface Filters {
  from: number;
  to: number;
  orgs: number[];
  onset: number | null;
  sex: number | null;
  age: number | null;
}

export type Tab = 'overview' | 'organisms' | 'demographics' | 'resistance' | 'mortality' | 'treatment';
/** Filters a tab can show; see TAB_FILTERS in lib/data.ts. */
export type FilterKey = 'years' | 'orgs' | 'onset' | 'sex' | 'age';
export type Metric = 'incidence' | 'share' | 'count';
