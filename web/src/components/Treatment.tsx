import { useRef, useState } from 'react';
import type { Dataset } from '../types';
import { fmt, niceMax } from '../lib/format';
import { ChartFrame, H, W } from './charts';

/**
 * Colours by treatment category, effective in blues, ineffective in orange,
 * none in grey (validated set; values are also in the tooltip and table).
 */
const DAY_COLORS: Record<string, string> = {
  'No antimicrobials': 'var(--tx-none)',
  'Ineffective only': 'var(--tx-ineffective)',
  'Other effective': 'var(--tx-other)',
  'First-line': 'var(--tx-first)',
  'Multiple effective': 'var(--tx-multiple)',
};
const H72_COLORS = ['var(--tx-multiple)', 'var(--tx-ineffective)', 'var(--tx-none)'];
/** Group names that are not taxa, so stay upright. */
const NOT_TAXA = new Set(['Fungi']);

/** Italic for genus or species names ("Klebsiella", "S. aureus"), upright for other groups. */
function GroupName({ name }: { name: string }) {
  const taxon = !NOT_TAXA.has(name) && /^[A-Z][a-z]*\.? ?[a-z]*$/.test(name);
  const label = name.replace('. ', '. ');
  return taxon ? <i className="taxon">{label}</i> : <>{label}</>;
}

interface DayData { days: number[]; categories: string[]; counts: number[][] }

function byDay(data: Dataset): DayData | null {
  const t = data.treatment;
  if (!t?.byDay?.length || !t.categories) return null;
  const days = [...new Set(t.byDay.map((r) => r[0]))].sort((a, b) => a - b);
  const counts = days.map(() => t.categories!.map(() => 0));
  for (const [d, c, n] of t.byDay) counts[days.indexOf(d)][c] += n;
  return { days, categories: t.categories, counts };
}

interface H72Data { groups: string[]; outcomes: string[]; pct: number[][] }

function first72h(data: Dataset): H72Data | null {
  const t = data.treatment;
  if (!t?.first72h?.length || !t.groups || !t.outcomes) return null;
  const pct = t.groups.map(() => t.outcomes!.map(() => 0));
  for (const [g, o, p] of t.first72h) pct[g][o] = p;
  return { groups: t.groups, outcomes: t.outcomes, pct };
}

/** Range of effective first-line treatment and how much of the rest resistance explains. */
export function treatmentLede(data: Dataset): React.ReactNode {
  const h = first72h(data);
  if (!h) return 'Antimicrobial treatment of patients with bloodstream infections.';
  const rows = h.groups.map((g, i) => ({ g, eff: h.pct[i][0], res: h.pct[i][1], other: h.pct[i][2] }))
    .sort((a, b) => a.eff - b.eff);
  const lo = rows[0];
  const hi = rows[rows.length - 1];
  const maxRes = [...rows].sort((a, b) => b.res - a.res)[0];
  const resMostlySmaller = rows.filter((r) => r.res < r.other).length > rows.length / 2;
  return (
    <>
      {lo.eff > 50 ? 'Most' : 'Many'} patients received an effective first-line antimicrobial within 72 hours of the
      blood culture, from {Math.round(lo.eff)}% for <GroupName name={lo.g} /> to {Math.round(hi.eff)}% for{' '}
      <GroupName name={hi.g} />.{resMostlySmaller && (
        <> When they did not, it was more often because no antimicrobial, an inactive one or a non-first-line drug was
          given than because of resistance to the first-line drug, which reached at most {Math.round(maxRes.res)}%
          (<GroupName name={maxRes.g} />).</>
      )}
    </>
  );
}

export function Treatment({ data }: { data: Dataset }) {
  const day = byDay(data);
  const h72 = first72h(data);
  if (!day && !h72) {
    return <p className="empty">No treatment data are available. Supply the treatment tables and run the pipeline again.</p>;
  }
  return (
    <>
      {day && <DayChart d={day} />}
      {h72 && <First72h h={h72} />}
    </>
  );
}

function DayChart({ d }: { d: DayData }) {
  const [hover, setHover] = useState<number | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const n = d.days.length;
  const totals = d.counts.map((c) => c.reduce((a, b) => a + b, 0));
  const max = niceMax(Math.max(...totals) * 1.04);
  const y = (v: number) => H - (v / max) * H;
  const band = W / n;
  const barW = band * 0.62;
  const center = (i: number) => band * (i + 0.5);
  const dayLabel = (day: number) => (day === 0 ? 'Day 0 (culture)' : `Day ${day}`);
  const onMove = (e: React.PointerEvent) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    setHover(Math.min(n - 1, Math.max(0, Math.floor(((e.clientX - r.left) / r.width) * n))));
  };
  return (
    <section className="block" aria-labelledby="tx-day-h">
      <h2 id="tx-day-h">Treatment by day</h2>
      <p className="block-caption">
        Patients by the antimicrobials they received each day, from the day before the positive blood culture to 15
        days after. Each patient is counted once per day, in one category based on all antimicrobials received.
      </p>
      <div className="legend">
        {[...d.categories].reverse().map((c) => (
          <span key={c}><i style={{ background: DAY_COLORS[c] ?? 'var(--unknown)' }} />{c}</span>
        ))}
      </div>
      <div className="chart-pad">
        <ChartFrame
          height={300}
          label={`Stacked bars of patients by treatment category for days ${d.days[0]} to ${d.days[n - 1]}.`}
          yTicks={[0, 1, 2, 3, 4].map((k) => ({ label: fmt((max * k) / 4), frac: k / 4 }))}
          xTicks={d.days.map((day, i) => ({ label: String(day), frac: (i + 0.5) / n }))}
          overlay={(
            <div ref={ref} className="chart-hover" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
              {hover !== null && (
                <div className="tooltip num" style={{
                  left: `${(center(hover) / W) * 100}%`,
                  transform: `translateX(${hover > n / 2 ? 'calc(-100% - 16px)' : '16px'})`,
                }}>
                  <strong>{dayLabel(d.days[hover])}</strong>
                  {[...d.categories].reverse().map((c) => {
                    const v = d.counts[hover][d.categories.indexOf(c)];
                    return <span key={c}>{c}: {v.toLocaleString('en-CA')} ({totals[hover] ? Math.round((100 * v) / totals[hover]) : 0}%)</span>;
                  })}
                  <span>Total: {totals[hover].toLocaleString('en-CA')}</span>
                </div>
              )}
            </div>
          )}
        >
          {d.counts.map((c, i) => {
            let base = 0;
            return (
              <g key={d.days[i]} opacity={hover === null || hover === i ? 1 : 0.55}>
                {c.map((v, k) => {
                  const top = base + v;
                  const rect = (
                    <rect key={k} x={center(i) - barW / 2} width={barW} y={y(top)} height={Math.max(0, y(base) - y(top))}
                      fill={DAY_COLORS[d.categories[k]] ?? 'var(--unknown)'} className="tx-seg" />
                  );
                  base = top;
                  return rect;
                })}
              </g>
            );
          })}
        </ChartFrame>
      </div>
      <p className="footnote">Days after the positive blood culture. Patient numbers fall over time as patients are discharged, die or stop treatment.</p>
    </section>
  );
}

function First72h({ h }: { h: H72Data }) {
  return (
    <section className="block" aria-labelledby="tx-72-h">
      <h2 id="tx-72-h">Treatment in the first 72 hours</h2>
      <p className="block-caption">
        Share of patients by the treatment they received within 72 hours of the blood culture, judged against the
        isolate&apos;s susceptibility.
      </p>
      <div className="legend">
        {h.outcomes.map((o, k) => <span key={o}><i style={{ background: H72_COLORS[k] ?? 'var(--unknown)' }} />{o}</span>)}
      </div>
      <div className="tx72" role="table" aria-label="Treatment in the first 72 hours by pathogen group">
        <div className="tx72-row tx72-head" role="row">
          <span role="columnheader">Pathogen</span>
          <span role="columnheader" aria-hidden="true" />
          {h.outcomes.map((o) => <span key={o} role="columnheader" className="tx72-num">{o}</span>)}
        </div>
        {h.groups.map((g, i) => (
          <div key={g} className="tx72-row" role="row">
            <span role="rowheader" className="tx72-name"><GroupName name={g} /></span>
            <div className="tx72-bar" aria-hidden="true">
              {h.pct[i].map((p, k) => (
                <span key={k} style={{ width: `${p}%`, background: H72_COLORS[k] ?? 'var(--unknown)' }}
                  title={`${h.outcomes[k]}: ${p.toFixed(1)}%`} />
              ))}
            </div>
            {h.pct[i].map((p, k) => <span key={k} role="cell" className="num tx72-num">{p.toFixed(1)}%</span>)}
          </div>
        ))}
      </div>
    </section>
  );
}
