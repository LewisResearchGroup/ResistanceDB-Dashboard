import { useMemo, useRef, useState } from 'react';
import type { Dataset, Filters, Metric } from '../types';
import { isUnfiltered, per100k, slope, yearly, type YearStats } from '../lib/data';
import { fmt, niceMax, pct /* , signed (incidence tile) */ } from '../lib/format';
import { ChartFrame, H, Spark, W, xAt, yearTicks } from './charts';

const ONSET_COLORS: Record<string, string> = {
  'Community onset': 'var(--community)',
  'Healthcare-associated': 'var(--healthcare)',
  'Hospital-acquired': 'var(--hospital)',
  Unknown: 'var(--unknown)',
};
const ONSET_LEGEND: Record<string, string> = {
  'Hospital-acquired': 'Hospital-acquired (after 72 h)',
};

interface Props {
  data: Dataset;
  filters: Filters;
  metric: Metric;
  onMetric: (m: Metric) => void;
}

export function Overview({ data, filters, metric, onMetric }: Props) {
  const stats = useMemo(() => yearly(data, filters), [data, filters]);
  const total = stats.reduce((s, y) => s + y.total, 0);

  if (total === 0) {
    return <p className="empty">No isolates match these filters. Try widening the period or clearing a filter.</p>;
  }

  return (
    <>
      <Kpis data={data} filters={filters} stats={stats} total={total} />
      <TrendChart data={data} stats={stats} metric={metric} onMetric={onMetric} />
    </>
  );
}

interface Kpi {
  label: React.ReactNode;
  value: string;
  note: string;
  spark: number[];
  domain?: [number, number];
}

/**
 * Cohort, incidence and (when supplied) 30-day mortality, all computed from the
 * data. No resistance tile: resistance is not linked to organisms or to the cohort.
 */
function Kpis({ data, filters, stats, total }: { data: Dataset; filters: Filters; stats: YearStats[]; total: number }) {
  const first = stats[0];
  const last = stats[stats.length - 1];
  const multiYear = stats.length > 1;
  // Per 100,000 is off for now (see the incidence tile below).
  // const inc = stats.map((s) => per100k(data, s.year, s.total));
  const mort = stats.map((s) => (s.known30 ? s.deaths30 / s.known30 : NaN));
  const deaths = stats.reduce((a, s) => a + s.deaths30, 0);
  const known = stats.reduce((a, s) => a + s.known30, 0);
  // Fixed 0-30% scale (or higher if needed) so stable mortality looks stable.
  const mortDomain: [number, number] = [0, Math.max(0.3, ...mort.filter(Number.isFinite))];
  // Change in percentage points per year, as the beta in manuscript Figure 6C.
  const mortSlope = slope(stats.map((s) => s.year), mort.map((m) => m * 100));
  const patients = isUnfiltered(data, filters) ? data.meta.cohort?.patients : undefined;
  const hasMortality = data.cube.some((r) => r[7] > 0);

  const items: Kpi[] = [
    {
      label: `Infections, ${first.year}-${last.year}`, value: total.toLocaleString('en-CA'),
      note: patients
        ? `in ${patients.toLocaleString('en-CA')} patients, ${data.meta.organisms.length} pathogens`
        : `${last.total.toLocaleString('en-CA')} in ${last.year}`,
      spark: stats.map((s) => s.total),
    },
    // Off for now: no rates per 100,000 on the Overview. Uncomment with `inc` above.
    // {
    //   label: `Incidence per 100,000, ${last.year}`, value: fmt(inc[inc.length - 1]),
    //   note: multiYear ? `${signed((inc[inc.length - 1] / inc[0] - 1) * 100)} from ${fmt(inc[0])} in ${first.year}` : 'single year',
    //   spark: inc,
    // },
  ];
  // 30-day mortality is optional in the extract (the minimum extract for the
  // Overview and Resistance tabs leaves it out); the tile shows only with it.
  if (hasMortality) items.push(
    {
      label: `30-day mortality, ${first.year}-${last.year}`, value: pct(known ? deaths / known : NaN, 1),
      note: Number.isFinite(mortSlope)
        ? `trend ${mortSlope >= 0 ? '+' : '-'}${Math.abs(mortSlope).toFixed(2)} points per year`
        : `${deaths.toLocaleString('en-CA')} deaths among ${known.toLocaleString('en-CA')} with follow-up`,
      spark: mort, domain: mortDomain,
    },
  );

  return (
    <section className="kpis" aria-label="Key figures">
      {items.map((k, i) => (
        <div className="kpi" key={i}>
          <div className="kpi-label">{k.label}</div>
          <div className="kpi-value num">{k.value}</div>
          <div className="kpi-foot">
            {multiYear && <Spark values={k.spark} domain={k.domain} className="kpi-spark" />}
            <span>{k.note}</span>
          </div>
        </div>
      ))}
    </section>
  );
}

// 'incidence' (per 100,000) is off for now; add it back first in the list to show it again.
const METRICS: Metric[] = [/* 'incidence', */ 'count', 'share'];
const METRIC_LABEL: Record<Metric, string> = { incidence: 'Per 100,000', share: 'Share', count: 'Count' };
const TITLES: Record<Metric, string> = {
  incidence: 'Incidence per 100,000 residents',
  share: 'Share of infections',
  count: 'Infections per year',
};
const CAPTIONS: Record<Metric, string> = {
  incidence: 'Bloodstream infections per 100,000 residents, split by where the infection was acquired. Rates use the whole Calgary population as the denominator.',
  share: 'Each year\'s infections by where they were acquired, as a percentage of that year.',
  count: 'Number of bloodstream infections each year, split by where the infection was acquired.',
};

function TrendChart({ data, stats, metric, onMetric }: {
  data: Dataset; stats: YearStats[]; metric: Metric; onMetric: (m: Metric) => void;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const plotRef = useRef<HTMLDivElement>(null);
  const n = stats.length;
  const share = metric === 'share';
  const conv = (v: number, yi: number) => {
    if (metric === 'incidence') return per100k(data, stats[yi].year, v);
    if (share) return stats[yi].total ? (100 * v) / stats[yi].total : 0;
    return v;
  };
  const show = (v: number) => (share ? `${v.toFixed(1)}%` : fmt(v));
  const onsets = data.meta.onsets
    .map((name, i) => ({ name, i }))
    .filter(({ i }) => stats.some((s) => s.byOnset[i] > 0));

  // Running totals per layer, bottom to top.
  const layers: number[][] = [];
  onsets.forEach(({ i }, li) => {
    layers.push(stats.map((s, yi) => conv(s.byOnset[i], yi) + (li ? layers[li - 1][yi] : 0)));
  });
  const totals = layers[layers.length - 1] ?? stats.map(() => 0);
  const max = share ? 100 : niceMax(Math.max(...totals) * 1.04);
  const y = (v: number) => H - (v / max) * H;
  const pts = (vals: number[]) => vals.map((v, i) => `${xAt(i, n).toFixed(1)},${y(v).toFixed(1)}`);
  const unit = metric === 'incidence' ? 'per 100,000' : share ? 'percent of infections' : 'infections';

  const onMove = (e: React.PointerEvent) => {
    const r = plotRef.current?.getBoundingClientRect();
    if (!r || n < 1) return;
    const frac = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    setHover(n === 1 ? 0 : Math.round(frac * (n - 1)));
  };

  const hoverStats = hover === null ? null : stats[hover];
  const commIdx = onsets.length ? onsets[0].i : 0;

  return (
    <section className="block" aria-labelledby="trend-h">
      <div className="block-head">
        <div className="block-intro">
          {/* Both texts are laid out and the inactive one is hidden, so the block keeps
              the taller height and the chart does not jump when the measure changes. */}
          <h2 id="trend-h" className="swap">
            {METRICS.map((m) => <span key={m} className={m === metric ? undefined : 'swap-hidden'}>{TITLES[m]}</span>)}
          </h2>
          <div className="swap">
            {METRICS.map((m) => <p key={m} className={m === metric ? undefined : 'swap-hidden'}>{CAPTIONS[m]}</p>)}
          </div>
        </div>
        <div className="segmented" role="group" aria-label="Measure">
          {METRICS.map((m) => (
            <button key={m} type="button" aria-pressed={metric === m} onClick={() => onMetric(m)}>
              {METRIC_LABEL[m]}
            </button>
          ))}
        </div>
      </div>
      <div className="legend">
        {onsets.map(({ name }) => (
          <span key={name}><i style={{ background: ONSET_COLORS[name] ?? 'var(--unknown)' }} />
            {ONSET_LEGEND[name] ?? name}</span>
        ))}
      </div>
      <div className="chart-pad chart-pad-wide">
        <ChartFrame
          height={300}
          label={`Stacked area chart of ${unit} by year and acquisition. ${stats[n - 1].year}: ${onsets.map(({ name, i }) => `${name} ${show(conv(stats[n - 1].byOnset[i], n - 1))}`).join(', ')}.`}
          yTicks={[0, 1, 2, 3, 4].map((k) => ({ label: share ? `${25 * k}%` : fmt((max * k) / 4), frac: k / 4 }))}
          xTicks={yearTicks(stats.map((s) => s.year))}
          overlay={(
            <div ref={plotRef} className="chart-hover" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
              {hoverStats && (
                <>
                  <div className="hover-line" style={{ left: `${(xAt(hover!, n) / W) * 100}%` }} />
                  <div className="tooltip num" style={{
                    left: `${(xAt(hover!, n) / W) * 100}%`,
                    transform: `translateX(${hover! > n / 2 ? 'calc(-100% - 12px)' : '12px'})`,
                  }}>
                    <strong>{hoverStats.year}</strong>
                    {onsets.map(({ name, i }) => (
                      <span key={name}>{name}: {show(conv(hoverStats.byOnset[i], hover!))}</span>
                    ))}
                    {share
                      ? <span>Infections: {hoverStats.total.toLocaleString('en-CA')}</span>
                      : <span>Total: {fmt(totals[hover!])}</span>}
                  </div>
                </>
              )}
              {!share && (
                <div className="end-label num" style={{ top: `${(y(totals[n - 1]) / H) * 100}%` }}>
                  <strong>{fmt(totals[n - 1])}</strong><span>Total</span>
                </div>
              )}
              {onsets.length > 1 && (
                <div className="end-label num" style={{ top: `${(y(layers[0][n - 1] / 2) / H) * 100}%` }}>
                  <strong>{show(conv(stats[n - 1].byOnset[commIdx], n - 1))}</strong>
                  <span>{onsets[0].name}</span>
                </div>
              )}
            </div>
          )}
        >
          {layers.map((top, li) => {
            const bottom = li ? layers[li - 1] : stats.map(() => 0);
            const d = `M${pts(top).join(' L')} L${pts(bottom).reverse().join(' L')} Z`;
            return <path key={onsets[li].name} d={d} fill={ONSET_COLORS[onsets[li].name] ?? 'var(--unknown)'} className="area" />;
          })}
          {!share && <path d={`M${pts(totals).join(' L')}`} className="line-total" />}
        </ChartFrame>
      </div>
    </section>
  );
}
