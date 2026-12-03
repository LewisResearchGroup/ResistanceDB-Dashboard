import { useMemo, useRef, useState } from 'react';
import type { Dataset, Filters } from '../types';
import { ageCounts, ageSexSeries, density, MAX_AGE, medianAge, type AgeSexSeries } from '../lib/data';
import { fmt, niceMax } from '../lib/format';
import { ChartFrame, H, linePath, W, xAt } from './charts';

/** Female and male, as in the manuscript's demographic figures (validated pair). */
const SEX_COLORS: Record<string, string> = { Female: 'var(--female)', Male: 'var(--male)' };
/** The organisms the manuscript compares by sex, used when none are selected. */
const DEFAULT_BY_SEX = ['Staphylococcus aureus', 'Pseudomonas aeruginosa', 'Enterococcus faecalis', 'Escherichia coli'];
const AGE_TICKS = [0, 25, 50, 75, 100];

/** Organism name; `short` uses the abbreviation (E. coli, GAS) for narrow places. */
function OrgLabel({ data, org, suffix, short = false }: { data: Dataset; org: number; suffix?: string; short?: boolean }) {
  const m = data.meta.organisms[org];
  const name = short ? m.short.replace('. ', '.\u00a0') : m.name;
  return <>{m.italic ? <i className="taxon">{name}</i> : name}{suffix}</>;
}

/** Area path of a density over ages 0-100 in the chart box, scaled to `max`. */
function densityPath(dens: number[], max: number, height: number): { area: string; line: string } {
  const pts = dens.map((v, a) => `${((a / MAX_AGE) * W).toFixed(1)},${(height - (v / max) * height * 0.95).toFixed(1)}`);
  return { area: `M0,${height} L${pts.join(' L')} L${W},${height} Z`, line: `M${pts.join(' L')}` };
}

export function Demographics({ data, filters }: { data: Dataset; filters: Filters }) {
  const counts = useMemo(() => ageCounts(data, filters), [data, filters]);
  const series = useMemo(() => ageSexSeries(data, filters), [data, filters]);
  const orgs = data.meta.organisms.map((_, i) => i).filter((o) => counts.has(o));

  if (!orgs.length) {
    return <p className="empty">No organisms match these filters. Try widening the organism selection.</p>;
  }
  const bySexOrgs = filters.orgs.length
    ? orgs.slice(0, 8)
    : DEFAULT_BY_SEX.map((n) => data.meta.organisms.findIndex((o) => o.name === n)).filter((o) => counts.has(o));

  return (
    <>
      <AgeRidges data={data} orgs={orgs} counts={counts} />
      {bySexOrgs.length > 0 && <AgeBySex data={data} orgs={bySexOrgs} counts={counts} />}
      {series.length > 0 && <IncidenceBySex data={data} series={series} />}
    </>
  );
}

function AgeRidges({ data, orgs, counts }: {
  data: Dataset; orgs: number[]; counts: ReturnType<typeof ageCounts>;
}) {
  const [y0, y1] = data.meta.years;
  return (
    <section className="block" aria-labelledby="ridge-h">
      <h2 id="ridge-h">Age at infection</h2>
      <p className="block-caption">
        Distribution of patient age for each organism, {y0}-{y1}, with the median age (line) and number of
        infections. Each row has its own scale.
      </p>
      <div className="ridges">
        <div className="ridge-head" aria-hidden="true"><span /><span /><span>Median</span><span>Infections</span></div>
        {orgs.map((o) => {
          const c = counts.get(o)!;
          const dens = density(c.all);
          const med = medianAge(c.all);
          const n = c.all.reduce((a, b) => a + b, 0);
          const { area, line } = densityPath(dens, Math.max(...dens), 100);
          return (
            <div className="ridge" key={o}
              title={`${data.meta.organisms[o].name}: median age ${fmt(med)}, ${n.toLocaleString('en-CA')} infections`}>
              <span className="ridge-name">
                <span className="wide-only"><OrgLabel data={data} org={o} /></span>
                <span className="narrow-only"><OrgLabel data={data} org={o} short /></span>
              </span>
              <svg className="ridge-svg" viewBox={`0 0 ${W} 100`} preserveAspectRatio="none" role="img"
                aria-label={`Age distribution, median ${fmt(med)} years`}>
                <path d={area} className="ridge-area" />
                <path d={line} className="ridge-line" />
                <path d={`M${((med / MAX_AGE) * W).toFixed(1)},0 L${((med / MAX_AGE) * W).toFixed(1)},100`} className="ridge-median" />
              </svg>
              <span className="num ridge-stat">{fmt(med)}</span>
              <span className="num ridge-stat">{n.toLocaleString('en-CA')}</span>
            </div>
          );
        })}
        <div className="ridge ridge-axis" aria-hidden="true">
          <span />
          <div className="ridge-ticks">
            {AGE_TICKS.map((t) => <span key={t} style={{ left: `${t}%` }}>{t === MAX_AGE ? '100+' : t}</span>)}
          </div>
          <span /><span />
        </div>
        <div className="ridge-xlabel" aria-hidden="true">Age (years)</div>
      </div>
    </section>
  );
}

function SexLegend({ data }: { data: Dataset }) {
  return (
    <div className="legend">
      {data.meta.sexes.filter((s) => SEX_COLORS[s]).map((s) => (
        <span key={s}><i style={{ background: SEX_COLORS[s] }} />{s}</span>
      ))}
    </div>
  );
}

function AgeBySex({ data, orgs, counts }: {
  data: Dataset; orgs: number[]; counts: ReturnType<typeof ageCounts>;
}) {
  const sexes = data.meta.sexes.map((name, i) => ({ name, i })).filter(({ name }) => SEX_COLORS[name]);
  return (
    <section className="block" aria-labelledby="sex-h">
      <h2 id="sex-h">Age by sex</h2>
      <p className="block-caption">
        Distribution of patient age by sex. Each sex is scaled to its own total, so the shapes compare where in
        life infections occur, not how many.
      </p>
      <SexLegend data={data} />
      <div className="panel-grid">
        {orgs.map((o) => {
          const c = counts.get(o)!;
          const dens = sexes.map(({ i }) => density(c.bySex[i]));
          const max = Math.max(...dens.flat());
          const meds = sexes.map(({ i }) => medianAge(c.bySex[i]));
          return (
            <div className="panel" key={o}>
              <h3 className="panel-title"><OrgLabel data={data} org={o} /></h3>
              <svg className="panel-svg" viewBox={`0 0 ${W} 100`} preserveAspectRatio="none" role="img"
                aria-label={`Age by sex: ${sexes.map(({ name }, k) => `${name} median ${fmt(meds[k])}`).join(', ')}`}>
                {sexes.map(({ name }, k) => {
                  const { area, line } = densityPath(dens[k], max, 100);
                  return (
                    <g key={name}>
                      <path d={area} fill={SEX_COLORS[name]} className="sex-area" />
                      <path d={line} stroke={SEX_COLORS[name]} className="sex-line" />
                    </g>
                  );
                })}
              </svg>
              <div className="panel-axis" aria-hidden="true">
                {[0, 50, 100].map((t) => <span key={t} style={{ left: `${t}%` }}>{t === 100 ? '100+' : t}</span>)}
              </div>
              <p className="panel-note">
                Median {sexes.map(({ name }, k) => `${name.toLowerCase()} ${fmt(meds[k])}`).join(', ')}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function IncidenceBySex({ data, series }: { data: Dataset; series: AgeSexSeries[] }) {
  return (
    <section className="block" aria-labelledby="agesex-h">
      <h2 id="agesex-h">Incidence by age and sex</h2>
      <p className="block-caption">
        Infections per 100,000 residents of the same age group and sex, for groups where the rate changed most.
        Each panel has its own scale, starting at zero.
      </p>
      <SexLegend data={data} />
      <div className="panel-grid">
        {series.map((s) => <IncidencePanel key={`${s.org}:${s.group}`} data={data} s={s} />)}
      </div>
    </section>
  );
}

function IncidencePanel({ data, s }: { data: Dataset; s: AgeSexSeries }) {
  const [hover, setHover] = useState<number | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const [y0, y1] = data.meta.years;
  const n = y1 - y0 + 1;
  const sexes = data.meta.sexes.map((name, i) => ({ name, i })).filter(({ name, i }) =>
    SEX_COLORS[name] && s.bySex[i].some(Number.isFinite));
  const max = niceMax(Math.max(...sexes.flatMap(({ i }) => s.bySex[i].filter(Number.isFinite))) * 1.05);
  const y = (v: number) => H - (v / max) * H;
  const onMove = (e: React.PointerEvent) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    setHover(Math.round(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * (n - 1)));
  };
  return (
    <div className="panel">
      <h3 className="panel-title"><OrgLabel data={data} org={s.org} short suffix={`, age ${s.group}`} /></h3>
      <div className="chart-pad chart-pad-panel">
        <ChartFrame
          height={150}
          label={`Incidence per 100,000 by sex, ${y0}-${y1}`}
          yTicks={[0, 0.5, 1].map((k) => ({ label: fmt(max * k), frac: k }))}
          xTicks={[2010, 2015, 2020].filter((t) => t >= y0 && t <= y1).map((t) => ({ label: String(t), frac: (t - y0) / (n - 1) }))}
          overlay={(
            <div ref={ref} className="chart-hover" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
              {hover !== null && (
                <>
                  <div className="hover-line" style={{ left: `${(xAt(hover, n) / W) * 100}%` }} />
                  <div className="tooltip num" style={{
                    left: `${(xAt(hover, n) / W) * 100}%`,
                    transform: `translateX(${hover > n / 2 ? 'calc(-100% - 12px)' : '12px'})`,
                  }}>
                    <strong>{y0 + hover}</strong>
                    {sexes.map(({ name, i }) => (
                      <span key={name}>{name}: {Number.isFinite(s.bySex[i][hover]) ? fmt(s.bySex[i][hover]) : 'no value'}</span>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}
        >
          {sexes.map(({ name, i }) => (
            <path key={name} d={linePath(s.bySex[i], y)} stroke={SEX_COLORS[name]} className="sex-trend" />
          ))}
        </ChartFrame>
      </div>
    </div>
  );
}
