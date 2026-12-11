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
  /** The drug's download (a per-drug isolate ID and MIC), relative to the data folder. */
  file: string;
  /** [MIC label as reported, isolates], lowest to highest; empty when only zones were reported. */
  dist: [string, number][];
  /** Isolates with a Kirby-Bauer zone diameter for this drug (0 or absent: none). */
  zoneTested?: number;
  /** [zone diameter in mm, isolates], smallest first. */
  zoneDist?: [number, number][];
  /**
   * Measurements (every repeat, not isolates) by the method that produced them,
   * [method, measurements] in a fixed order (pipeline/resistance.py METHODS);
   * empty or absent when the methods are not known.
   */
  methods?: { mic: [string, number][]; zone: [string, number][] };
  /**
   * `dist` split by method: [MIC label, method, isolates], each isolate under
   * the method of the MIC the distribution counts; absent when not known.
   */
  distMethods?: [string, string, number][];
}

export type CubeRow = [number, number, number, number | null, number | null, number, number | null, number | null];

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
    /** Counts after each cohort step (manuscript Figure S1), from pipeline/cohort.py;
        null for a step not in this release. */
    cohort?: Record<string, number | null>;
  };
  population: Record<string, number>;
  /**
   * [year, org, onset, sex, age band, isolates, 30-day deaths, known 30-day outcome].
   * Sex, age band and the 30-day columns are null when not in this release
   * (pipeline/release.py); the first four and isolates always have values.
   */
  cube: CubeRow[];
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
    /** Isolates with at least one Kirby-Bauer zone diameter. */
    zoneIsolates?: number;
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
