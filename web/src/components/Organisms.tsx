import { useMemo } from 'react';
import type { Dataset, Filters } from '../types';
import { ageStandardized, byOrganism, per100k, yearRange } from '../lib/data';
import { mean, signed } from '../lib/format';
import { Spark } from './charts';

/** Organism cards: age-standardized incidence per organism (manuscript Figure 2). */
export function Organisms({ data, filters }: { data: Dataset; filters: Filters }) {
  const orgs = useMemo(() => byOrganism(data, filters), [data, filters]);
  const years = yearRange(filters);
  const baseYears = Math.min(3, years.length);
  const baseLabel = baseYears > 1 ? `${years[0]}-${years[baseYears - 1]} average` : String(years[0]);
  // Age-standardized rates as given (manuscript Figure 2); crude rates only
  // when the data have no age-standardized table.
  const std = ageStandardized(data, filters);
  const panels = std.length
    ? std.map(({ org, rates }) => ({ org, rates }))
    : orgs.map(({ org, counts }) => ({ org, rates: counts.map((c, i) => per100k(data, years[i], c)) }));
  if (!panels.length) {
    return <p className="empty">No organisms match these filters. Try widening the period or the organism selection.</p>;
  }
  return (
    <section className="block" aria-labelledby="org-h">
      <h2 id="org-h">{std.length ? 'Age-standardized incidence' : 'Crude incidence'} per 100,000 residents</h2>
      <p className="block-caption">
        Rate in {years[years.length - 1]} and change from the {baseLabel}. Each panel has its own scale, starting at zero.
      </p>
      <div className="org-grid">
        {panels.map(({ org, rates }) => {
          const meta = data.meta.organisms[org];
          const finite = rates.filter(Number.isFinite);
          const last = rates[rates.length - 1];
          const base = mean(rates.slice(0, baseYears).filter(Number.isFinite));
          const change = base > 0 ? (last / base - 1) * 100 : NaN;
          return (
            <div className="org-card" key={meta.name}>
              <div className="org-head">
                <span className={meta.italic ? 'taxon org-name' : 'org-name'}>{meta.name}</span>
                <span className={`num org-change${change >= 15 ? ' up' : ''}`}>{years.length > 1 ? signed(change) : ''}</span>
              </div>
              <div className="org-body">
                <span className="org-value num">{Number.isFinite(last) ? last.toFixed(1) : '-'}</span>
                {years.length > 1 && finite.length > 1 && (
                  <Spark values={rates} area domain={[0, Math.max(...finite)]} className="org-spark" />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
