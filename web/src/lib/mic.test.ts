import { describe, expect, it } from 'vitest';
import { countAxis, micBars, normalizeMic } from './mic';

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
