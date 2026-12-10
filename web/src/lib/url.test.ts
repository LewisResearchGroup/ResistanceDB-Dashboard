import { describe, expect, it } from 'vitest';
import type { Dataset } from '../types';
import { readView, writeView } from './url';

const drug = (name: string, file: string) => ({ name, file });
// Two drugs added before Ciprofloxacin (position 21 in the numbered list) shift it, as in the 57-drug release.
const data = {
  meta: { years: [2006, 2024], organisms: [], onsets: [], sexes: [], ageBands: [] },
  resistance: {
    drugs: [
      drug('Amikacin', 'mic/amikacin.csv'), drug('Chloramphenicol', 'mic/chloramphenicol.csv'),
      drug('Ciprofloxacin', 'mic/ciprofloxacin.csv'), drug('Fusidic Acid', 'mic/fusidic-acid.csv'),
      drug('Plazomicin', 'mic/plazomicin.csv'),
    ],
  },
} as unknown as Dataset;

describe('drug in links', () => {
  it('names the drug by its file', () => {
    const v = readView(data, '?tab=resistance&drug=fusidic-acid');
    expect(v.drug).toBe(3);
    expect(writeView(data, v)).toBe('?tab=resistance&drug=fusidic-acid');
  });

  it('reads an old numbered link against the list it was made with', () => {
    expect(readView(data, '?drug=21').drug).toBe(2); // Ciprofloxacin, not whatever is now third
    expect(readView(data, '?drug=0').drug).toBe(0); // Amikacin
  });

  it('ignores a drug that is unknown or no longer listed', () => {
    expect(readView(data, '?drug=nope').drug).toBeNull();
    expect(readView(data, '?drug=54').drug).toBeNull(); // Vancomycin, not in this list
    expect(readView(data, '?drug=99').drug).toBeNull();
  });
});
