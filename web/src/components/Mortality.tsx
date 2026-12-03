import { useMemo, useRef, useState } from 'react';
import type { Dataset, Filters } from '../types';
import { yearly, type YearStats } from '../lib/data';
import { niceMax } from '../lib/format';
import { adjustBH, linearFit, type LinearFit } from '../lib/stats';
import { ChartFrame, H, W, xAt, yearTicks } from './charts';

/** The six species with their own mortality panel in the manuscript, used when none are selected. */
const DEFAULT_SPECIES = ['Escherichia coli', 'Staphylococcus aureus', 'Klebsiella pneumoniae',
  'Streptococcus pneumoniae', 'Enterococcus faecalis', 'Pseudomonas aeruginosa'];

export interface MortalitySeries {
  years: number[];
  /** Percent dying within 30 days, per year; NaN where no outcome is known. */
  pct: number[];
  deaths: number[];
  known: number[];
  fit: LinearFit;
}

export function mortalitySeries(stats: YearStats[]): MortalitySeries {
  const years = stats.map((s) => s.year);
  const pct = stats.map((s) => (s.known30 ? (100 * s.deaths30) / s.known30 : NaN));
  return {
    years, pct, deaths: stats.map((s) => s.deaths30), known: stats.map((s) => s.known30), fit: linearFit(years, pct),
  };
}

/** "beta = -0.02, R2 = 0.01, p = 0.77", as printed on the manuscript panels. */
export function fitText(fit: LinearFit, p: number, adjusted = false): string {
  if (!Number.isFinite(fit.slope)) return 'Too few years for a trend';
  const pText = p < 0.001 ? '< 0.001' : `= ${p.toFixed(2)}`;
  const beta = Math.abs(fit.slope) < 0.01 ? fit.slope.toFixed(3) : fit.slope.toFixed(2);
  return `β = ${beta}, R² = ${fit.r2.toFixed(2)}, ${adjusted ? 'adjusted p' : 'p'} ${pText}`;
}

export function Mortality({ data, filters }: { data: Dataset; filters: Filters }) {
  // The overall panel always covers every organism; the organism filter only picks the panels below.
  const overall = useMemo(() => mortalitySeries(yearly(data, { ...filters, orgs: [] })), [data, filters]);
  const species = useMemo(() => {
    const ids = filters.orgs.length
      ? filters.orgs
      : DEFAULT_SPECIES.map((n) => data.meta.organisms.findIndex((o) => o.name === n)).filter((o) => o >= 0);
    const series = ids.map((org) => ({ org, s: mortalitySeries(yearly(data, { ...filters, orgs: [org] })) }))
      .filter(({ s }) => s.known.some((k) => k > 0));
    const q = adjustBH(series.map(({ s }) => s.fit.p));
    return series.map((x, i) => ({ ...x, q: q[i] }));
  }, [data, filters]);

  if (!overall.known.some((k) => k > 0)) {
    return <p className="empty">No outcomes are known for these filters. Try widening the period or the organism selection.</p>;
  }
  // At least 0-30% as in the manuscript. The overall panel keeps its own scale so
  // selecting organisms never changes it; the organism panels share one scale.
  const scale = (ss: MortalitySeries[]) => Math.max(30, niceMax(Math.max(...ss.flatMap((s) => s.pct.filter(Number.isFinite)))));
  const max = scale([overall]);
  const speciesMax = scale(species.map((x) => x.s));
  const allDeaths = overall.deaths.reduce((a, b) => a + b, 0);
  const allKnown = overall.known.reduce((a, b) => a + b, 0);

  return (
    <>
      <section className="block" aria-labelledby="mort-h">
        <h2 id="mort-h">30-day mortality by year</h2>
        <p className="block-caption">
          Percent of patients who died within 30 days of the positive blood culture, with a least-squares trend line.
          β is the change in percentage points per year. {allDeaths.toLocaleString('en-CA')} deaths among{' '}
          {allKnown.toLocaleString('en-CA')} infections with known outcome; the last 30 days of the study are left out.
        </p>
        <div className="panel-main">
          <MortalityPanel title="All organisms" s={overall} p={overall.fit.p} max={max} height={260} />
        </div>
      </section>
      {species.length > 0 && (
        <section className="block" aria-labelledby="mort-sp-h">
          <h2 id="mort-sp-h">By organism</h2>
          <p className="block-caption">
            {filters.orgs.length ? 'The selected organisms' : 'The six most common organisms'}, on the same scale.
            p-values are adjusted across these panels (Benjamini-Hochberg).
          </p>
          <div className="panel-grid panel-grid-3">
            {species.map(({ org, s, q }) => {
              const m = data.meta.organisms[org];
              return (
                <MortalityPanel key={org} title={m.italic ? <i className="taxon">{m.name}</i> : m.name}
                  s={s} p={q} adjusted max={speciesMax} height={150} />
              );
            })}
          </div>
        </section>
      )}
    </>
  );
}

function MortalityPanel({ title, s, p, adjusted = false, max, height }: {
  title: React.ReactNode; s: MortalitySeries; p: number; adjusted?: boolean; max: number; height: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const n = s.years.length;
  const y = (v: number) => H - (v / max) * H;
  const { fit } = s;
  const onMove = (e: React.PointerEvent) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r || n < 1) return;
    setHover(n === 1 ? 0 : Math.round(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * (n - 1)));
  };
  const ticks = [0, 0.5, 1].map((k) => ({ label: `${Math.round(max * k)}%`, frac: k }));
  return (
    <div className="panel">
      <h3 className="panel-title">{title}</h3>
      <p className="panel-note num">{fitText(fit, p, adjusted)}</p>
      <div className="chart-pad chart-pad-panel">
        <ChartFrame
          height={height}
          label={`30-day mortality by year. ${fitText(fit, p, adjusted)}.`}
          yTicks={ticks}
          xTicks={height > 200 ? yearTicks(s.years) : [2008, 2012, 2016, 2020]
            .filter((t) => t >= s.years[0] && t <= s.years[n - 1])
            .map((t) => ({ label: String(t), frac: n > 1 ? (t - s.years[0]) / (n - 1) : 0.5 }))}
          overlay={(
            <div ref={ref} className="chart-hover" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
              {s.pct.map((v, i) => Number.isFinite(v) && (
                <div key={s.years[i]} className="mort-dot"
                  style={{ left: `${(xAt(i, n) / W) * 100}%`, top: `${(y(v) / H) * 100}%` }} />
              ))}
              {hover !== null && (
                <>
                  <div className="hover-line" style={{ left: `${(xAt(hover, n) / W) * 100}%` }} />
                  <div className="tooltip num" style={{
                    left: `${(xAt(hover, n) / W) * 100}%`,
                    transform: `translateX(${hover > n / 2 ? 'calc(-100% - 12px)' : '12px'})`,
                  }}>
                    <strong>{s.years[hover]}</strong>
                    {Number.isFinite(s.pct[hover])
                      ? <span>{s.pct[hover].toFixed(1)}% ({s.deaths[hover]} of {s.known[hover].toLocaleString('en-CA')})</span>
                      : <span>No known outcomes</span>}
                  </div>
                </>
              )}
            </div>
          )}
        >
          {Number.isFinite(fit.slope) && (
            <path className="fit-line" d={`M${xAt(0, n)},${y(fit.intercept + fit.slope * s.years[0])} L${xAt(n - 1, n)},${y(fit.intercept + fit.slope * s.years[n - 1])}`} />
          )}
        </ChartFrame>
      </div>
    </div>
  );
}
