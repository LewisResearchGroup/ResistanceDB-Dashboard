import { describe, expect, it } from 'vitest';
import type { Dataset, Filters } from '../types';
import { ageCounts, ageSexSeries, ageStandardized, density, medianAge, filterCube, isUnfiltered, scopeFilters, slope, yearly } from './data';
import { readView, writeView } from './url';

const meta: Dataset['meta'] = {
  generated: '', synthetic: true, years: [2010, 2017],
  organisms: [
    { name: 'Escherichia coli', short: 'E. coli', group: 'G-', italic: true },
    { name: 'Staphylococcus aureus', short: 'S. aureus', group: 'G+', italic: true },
  ],
  groups: ['G-', 'G+'],
  onsets: ['Community', 'Hospital'], sexes: ['Female', 'Male'], ageBands: ['0-17', '18+'],
  ageSexGroups: ['18-39', '65+'],
};

const data: Dataset = {
  meta,
  population: Object.fromEntries([2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017].map((y) => [y, 1e6])),
  cube: [
    [2010, 0, 0, 0, 1, 10, 1, 9],
    [2010, 1, 1, 1, 1, 5, 2, 5],
    [2017, 0, 1, 0, 0, 7, 0, 7],
  ],
  season: [[2010, 1, 0, 10], [2010, 7, 0, 30], [2010, 7, 1, 5]],
  ages: [[0, 0, 30, 2], [0, 1, 70, 3], [1, 1, 50, 4]],
  ageSexIncidence: [[2010, 0, 0, 0, 64.5], [2011, 0, 0, 1, 11.5], [2012, 1, 1, 1, 700]],
  ageStandardized: [[2010, 0, 70], [2011, 0, 72.5], [2017, 1, 50], [2009, 1, 99]],
  resistance: {
    synthetic: true, isolates: 3, medianTested: 2,
    drugs: [
      { name: 'Ceftriaxone', abbr: 'CRO', tested: 3, file: 'mic/ceftriaxone.csv', dist: [['<=1', 2], ['>4', 1]] },
      { name: 'Vancomycin', abbr: 'VAN', tested: 2, file: 'mic/vancomycin.csv', dist: [['1', 2]] },
    ],
  },
};

const all: Filters = { from: 2010, to: 2017, orgs: [], onset: null, sex: null, age: null };

describe('cube filtering', () => {
  it('applies every filter', () => {
    expect(filterCube(data, all)).toHaveLength(3);
    expect(filterCube(data, { ...all, orgs: [1] })).toHaveLength(1);
    expect(filterCube(data, { ...all, onset: 1, sex: 0 })).toEqual([[2017, 0, 1, 0, 0, 7, 0, 7]]);
    expect(filterCube(data, { ...all, to: 2016 })).toHaveLength(2);
  });

  it('sums per year with a zero for empty years', () => {
    const s = yearly(data, all);
    expect(s).toHaveLength(8);
    expect(s[0]).toMatchObject({ total: 15, byOnset: [10, 5], deaths30: 3, known30: 14 });
    expect(s[3].total).toBe(0);
  });
});

describe('url state', () => {
  it('round-trips a view', () => {
    const view = {
      tab: 'resistance' as const, metric: 'share' as const,
      filters: { from: 2011, to: 2016, orgs: [1], onset: 0, sex: null, age: 1 },
      drug: 1,
    };
    expect(readView(data, writeView(data, view))).toEqual(view);
  });

  it('ignores invalid values', () => {
    expect(readView(data, '?drug=2').drug).toBeNull();
    const v = readView(data, '?from=1900&to=abc&org=7,0&onset=9&tab=nope');
    expect(v.filters).toEqual({ ...all, from: 2010, orgs: [0] });
    expect(v.tab).toBe('overview');
  });
});

describe('unfiltered view', () => {
  it('is only the view with no filter', () => {
    expect(isUnfiltered(data, all)).toBe(true);
    expect(isUnfiltered(data, { ...all, to: 2016 })).toBe(false);
    expect(isUnfiltered(data, { ...all, orgs: [0] })).toBe(false);
    expect(isUnfiltered(data, { ...all, sex: 1 })).toBe(false);
  });
});

describe('slope', () => {
  it('fits a line and skips missing points', () => {
    expect(slope([1, 2, 3, 4], [2, 4, NaN, 8])).toBeCloseTo(2);
    expect(slope([1, 2], [1, 2])).toBeNaN();
  });
});



describe('age-standardized incidence', () => {
  it('passes the given rates through by year, highest average first', () => {
    const r = ageStandardized(data, all);
    expect(r.map((x) => x.org)).toEqual([0, 1]);
    expect(r[0].rates.slice(0, 2)).toEqual([70, 72.5]);
    expect(r[0].rates[2]).toBeNaN();
    expect(r[1].rates[7]).toBe(50);
  });

  it('applies the period and organism filters', () => {
    expect(ageStandardized(data, { ...all, orgs: [1] }).map((x) => x.org)).toEqual([1]);
    expect(ageStandardized(data, { ...all, from: 2012 }).map((x) => x.org)).toEqual([1]);
  });
});

describe('tab filters', () => {
  const f = { from: 2011, to: 2016, orgs: [1], onset: 1, sex: 0, age: 1 };
  it('clears the filters a tab does not show', () => {
    expect(scopeFilters('overview', f)).toEqual({ ...f, orgs: [], sex: null, age: null });
    expect(scopeFilters('organisms', f)).toEqual({ ...f, onset: null, sex: null, age: null });
    expect(scopeFilters('resistance', f)).toEqual({ ...f, orgs: [], onset: null, sex: null, age: null });
    expect(scopeFilters('demographics', f)).toEqual({ ...f, onset: null, sex: null, age: null });
  });

  it('reads the visible tabs from the URL and sends hidden ones to the overview', () => {
    expect(readView(data, '?tab=resistance').tab).toBe('resistance');
    for (const hidden of ['organisms', 'demographics', 'mortality', 'treatment']) {
      expect(readView(data, `?tab=${hidden}`).tab).toBe('overview');
    }
  });
});

describe('demographics', () => {
  it('counts ages per organism and sex', () => {
    const c = ageCounts(data, all).get(0)!;
    expect(c.all[30]).toBe(2);
    expect(c.bySex[1][70]).toBe(3);
    expect(ageCounts(data, { ...all, orgs: [1] }).has(0)).toBe(false);
  });

  it('takes the median of a histogram', () => {
    const h = new Array(101).fill(0);
    h[30] = 2; h[70] = 3;
    expect(medianAge(h)).toBe(70);
    h[30] = 3;
    expect(medianAge(h)).toBe(50);
    expect(medianAge(new Array(101).fill(0))).toBeNaN();
  });

  it('smooths into a density that sums to one', () => {
    const h = new Array(101).fill(0);
    h[50] = 10;
    const dn = density(h);
    expect(dn.reduce((a, b) => a + b, 0)).toBeCloseTo(1);
    expect(dn.indexOf(Math.max(...dn))).toBe(50);
  });

  it('passes age and sex incidence through by year', () => {
    const s = ageSexSeries(data, all);
    expect(s.map((x) => x.group)).toEqual(['18-39', '65+']);
    expect(s[0].bySex[0][0]).toBe(64.5);
    expect(s[0].bySex[1][1]).toBe(11.5);
    expect(s[0].bySex[0][1]).toBeNaN();
  });
});
