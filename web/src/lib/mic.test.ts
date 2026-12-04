import { describe, expect, it } from 'vitest';
import { countAxis, MAX_ZONE_BARS, micBars, normalizeMic, zoneBars } from './mic';

describe('MIC grouping for the plot', () => {
  it('puts readings on the doubling-dilution scale', () => {
    expect(normalizeMic('1.5')).toEqual({ qualifier: '', value: '2' });
    expect(normalizeMic('0.032')).toEqual({ qualifier: '', value: '0.03' });
    expect(normalizeMic('0.125')).toEqual({ qualifier: '', value: '0.12' });
    expect(normalizeMic('>8')).toEqual({ qualifier: '>=', value: '16' });
    expect(normalizeMic('<=0.25')).toEqual({ qualifier: '<=', value: '0.25' });
  });

  it('leaves other series alone', () => {
    // Trimethoprim-sulfamethoxazole as combined concentration: 10, 20, 40 ... 320.
    expect(normalizeMic('<=20')).toEqual({ qualifier: '<=', value: '20' });
    expect(normalizeMic('>=320')).toEqual({ qualifier: '>=', value: '320' });
  });

  it('merges spellings and groups neighbouring rare values', () => {
    const bars = micBars([['0.016', 1], ['0.023', 1], ['<=0.25', 500], ['0.75', 300], ['1', 100], ['>=32', 98]]);
    expect(bars.map((b) => [b.label, b.count])).toEqual([
      ['0.016–0.03', 2], ['≤0.25', 500], ['1', 400], ['≥32', 98],
    ]);
    expect(bars[2].reported).toEqual(['0.75', '1']);
  });
});

describe('count axis', () => {
  it('uses whole numbers', () => {
    expect(countAxis(2)).toEqual({ top: 2, ticks: [0, 1, 2] });
    expect(countAxis(6600).ticks).toEqual([0, 2000, 4000, 6000, 8000]);
    expect(countAxis(6600).ticks.every(Number.isInteger)).toBe(true);
  });
});

describe('zone diameter bars', () => {
  it('shows reported diameters only and groups neighbouring rare ones', () => {
    // 39 isolates: single isolates are rare; 6 mm (no zone) keeps its own bar.
    const bars = zoneBars([[6, 1], [10, 1], [23, 1], [24, 1], [25, 3], [28, 30], [34, 1], [43, 1]]);
    expect(bars.map((b) => [b.label, b.count])).toEqual([
      ['6', 1], ['10–24', 3], ['25', 3], ['28', 30], ['34–43', 2],
    ]);
    expect(bars[1].reported).toEqual([10, 23, 24]);
    expect(zoneBars([])).toEqual([]);
  });

  it('groups by share of isolates in large tables', () => {
    const bars = zoneBars([[20, 50], [21, 60], [25, 5000], [26, 4890]]);
    expect(bars.map((b) => b.label)).toEqual(['20–21', '25', '26']);
  });

  it('groups more of the diameters with few isolates when there are too many bars', () => {
    // A small table, as for ceftazidime: 30 diameters of 1-4 isolates each.
    const dist: [number, number][] = [[6, 5]];
    for (let mm = 10; mm < 40; mm++) dist.push([mm, mm === 25 ? 20 : 1 + (mm % 4)]);
    const total = dist.reduce((a, [, n]) => a + n, 0);
    const bars = zoneBars(dist);
    expect(bars.length).toBeLessThanOrEqual(MAX_ZONE_BARS);
    expect(bars[0]).toEqual({ label: '6', count: 5, reported: [6] });
    expect(bars.reduce((a, b) => a + b.count, 0)).toBe(total);
    expect(bars.flatMap((b) => b.reported)).toEqual(dist.map(([mm]) => mm));
    // The busiest diameter keeps its own bar; one with a single isolate is grouped.
    expect(bars.find((b) => b.label === '25')).toBeDefined();
    expect(bars.find((b) => b.label === '12')).toBeUndefined();
  });
});
