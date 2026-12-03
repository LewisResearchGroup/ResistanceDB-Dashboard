import { describe, expect, it } from 'vitest';
import { adjustBH, linearFit, studentTwoSided } from './stats';

describe('statistics', () => {
  it('matches reference t-distribution p-values', () => {
    // Reference values from R: 2 * pt(-t, df).
    expect(studentTwoSided(2.0, 10)).toBeCloseTo(0.07339, 4);
    expect(studentTwoSided(0.3, 15)).toBeCloseTo(0.76830, 4);
    expect(studentTwoSided(3.5, 5)).toBeCloseTo(0.01728, 4);
  });

  it('fits a line with R squared and a p-value', () => {
    const f = linearFit([1, 2, 3, 4, 5], [2.1, 3.9, 6.2, 7.8, 10.1]);
    expect(f.slope).toBeCloseTo(1.99, 2);
    expect(f.r2).toBeGreaterThan(0.99);
    expect(f.p).toBeLessThan(0.001);
    expect(linearFit([1, 2], [1, 2]).slope).toBeNaN();
  });

  it('skips missing points', () => {
    expect(linearFit([1, 2, 3, 4], [1, NaN, 3, 4]).n).toBe(3);
  });

  it('adjusts p-values with Benjamini-Hochberg', () => {
    // R: p.adjust(c(0.01, 0.04, 0.03, 0.5), 'BH') = 0.04 0.0533 0.0533 0.5
    const q = adjustBH([0.01, 0.04, 0.03, 0.5]);
    expect(q[0]).toBeCloseTo(0.04);
    expect(q[1]).toBeCloseTo(0.05333);
    expect(q[2]).toBeCloseTo(0.05333);
    expect(q[3]).toBeCloseTo(0.5);
  });
});
