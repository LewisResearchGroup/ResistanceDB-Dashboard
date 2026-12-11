import { useEffect, useMemo, useState } from 'react';
import type { Dataset, Filters, Metric, Tab } from './types';
import { ageCounts, ageStandardized, byOrganism, medianAge, /* per100k, */ scopeFilters, TAB_FILTERS, yearly } from './lib/data';
import { fmt, signed } from './lib/format';
import { LICENCE_URL, readView, VISIBLE_TABS, writeView, type ViewState } from './lib/url';
import { FilterBar } from './components/FilterBar';
import { SiteBar } from './components/SiteBar';
import { SiteFooter } from './components/SiteFooter';
import { Demographics } from './components/Demographics';
import { Organisms } from './components/Organisms';
import { fitText, Mortality, mortalitySeries } from './components/Mortality';
import { Treatment, treatmentLede } from './components/Treatment';
import { Overview } from './components/Overview';
import { Resistance } from './components/Resistance';

const DATA_URL = `${import.meta.env.BASE_URL}data/resistancedb.json`;

const ALL_TABS: { id: Tab; label: string; ready: boolean }[] = [
  { id: 'overview', label: 'Overview', ready: true },
  { id: 'organisms', label: 'Organisms', ready: true },
  { id: 'demographics', label: 'Demographics', ready: true },
  { id: 'resistance', label: 'Resistance', ready: true },
  { id: 'mortality', label: 'Mortality', ready: true },
  { id: 'treatment', label: 'Treatment', ready: true },
];
// Only the tabs in VISIBLE_TABS are shown; the rest stay in the code, hidden.
const TABS = ALL_TABS.filter((t) => VISIBLE_TABS.includes(t.id));

export default function App() {
  const [data, setData] = useState<Dataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<ViewState | null>(null);

  useEffect(() => {
    fetch(DATA_URL)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json() as Promise<Dataset>;
      })
      .then((d) => {
        setData(d);
        setView(readView(d, window.location.search));
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  // Keep the address bar in sync so any view can be shared as a link.
  useEffect(() => {
    if (data && view) window.history.replaceState(null, '', `${window.location.pathname}${writeView(data, view)}`);
  }, [data, view]);

  if (error) {
    return (
      <Shell>
        <main className="page">
          <h1>Data not available</h1>
          <p className="lede">The summary file <code>data/resistancedb.json</code> could not be loaded ({error}).
            Run <code>make demo</code> for synthetic data, or <code>make aggregate</code> with the real cohort.</p>
        </main>
      </Shell>
    );
  }
  if (!data || !view) return <Shell><main className="page"><p className="muted">Loading…</p></main></Shell>;

  const update = (patch: Partial<ViewState>) => setView({ ...view, ...patch });
  // Each tab sees only the filters it shows; the others keep their values for
  // the tabs that use them.
  const filters = scopeFilters(view.tab, view.filters);

  return (
    <Shell tab={view.tab} onTab={(tab) => update({ tab })}
      synthetic={data.meta.synthetic || !!data.resistance?.synthetic}>
      <main className="page">
        <Intro data={data} filters={filters} tab={view.tab} />
        <FilterBar data={data} filters={view.filters} show={TAB_FILTERS[view.tab]}
          onChange={(f) => update({ filters: f })} />
        {view.tab === 'overview' && (
          <Overview data={data} filters={filters} metric={view.metric}
            onMetric={(metric: Metric) => update({ metric })} />
        )}
        {view.tab === 'organisms' && <Organisms data={data} filters={filters} />}
        {view.tab === 'demographics' && <Demographics data={data} filters={filters} />}
        {view.tab === 'mortality' && <Mortality data={data} filters={filters} />}
        {view.tab === 'treatment' && <Treatment data={data} />}
        {view.tab === 'resistance' && (
          <Resistance data={data} selected={view.drug} onSelect={(drug) => update({ drug })} />
        )}
      </main>
    </Shell>
  );
}

function Shell({ children, tab, onTab, synthetic }: {
  children: React.ReactNode; tab?: Tab; onTab?: (t: Tab) => void; synthetic?: boolean;
}) {
  return (
    <div className="app">
      <SiteBar />
      <header className="topbar">
        <div className="topbar-inner">
          <div className="topbar-left">
            {/* The logo is in the site bar above now. */}
            {/* <div className="wordmark">ResistanceDB</div> */}
            {onTab && (
              <nav aria-label="Sections" className="tabs">
                {TABS.map((t) => (
                  <button key={t.id} type="button" className="tab" disabled={!t.ready}
                    aria-current={tab === t.id ? 'page' : undefined}
                    title={t.ready ? undefined : 'Coming soon'}
                    onClick={() => t.ready && onTab(t.id as Tab)}>
                    {t.label}
                  </button>
                ))}
              </nav>
            )}
          </div>
          {synthetic
            ? <div className="synthetic-note" role="note">Synthetic data, for demonstration only</div>
            : <div className="muted small topbar-sub">Calgary Bloodstream Infection Cohort</div>}
        </div>
      </header>
      {children}
      <Footer synthetic={synthetic} />
      <SiteFooter />
    </div>
  );
}

/** An organism's short name, italic for species (genus and species names). */
function OrgName({ data, org }: { data: Dataset; org: number }) {
  const m = data.meta.organisms[org];
  // Keep an abbreviated genus with its species ("K. pneumoniae") on one line.
  const name = m.short.replace('. ', '.\u00a0');
  return m.italic ? <i className="taxon">{name}</i> : <>{name}</>;
}

/** Highest rate, and the largest rise and fall, from the age-standardized rates. */
function organismsLede(data: Dataset, filters: Filters): React.ReactNode {
  const rows = ageStandardized(data, filters);
  if (!rows.length) return 'Incidence per 100,000 residents for each study pathogen.';
  const n = filters.to - filters.from + 1;
  const lastOf = (r: number[]) => r[r.length - 1];
  const top = [...rows].sort((a, b) => lastOf(b.rates) - lastOf(a.rates))[0];
  let changes: React.ReactNode = null;
  if (n >= 6 && rows.length > 1) {
    const change = rows
      .map(({ org, rates }) => {
        const base = rates.slice(0, 3).filter(Number.isFinite);
        const b = base.reduce((x, y) => x + y, 0) / base.length;
        return { org, c: b > 0 ? (lastOf(rates) / b - 1) * 100 : NaN };
      })
      .filter((x) => Number.isFinite(x.c))
      .sort((a, b) => b.c - a.c);
    const up = change[0]?.c > 0 ? change[0] : null;
    const down = change[change.length - 1]?.c < 0 ? change[change.length - 1] : null;
    const since = `${filters.from}-${filters.from + 2}`;
    if (up && down) {
      changes = <> The largest rise from {since} was <OrgName data={data} org={up.org} /> ({signed(up.c)}) and the
        largest fall <OrgName data={data} org={down.org} /> ({signed(down.c)}).</>;
    } else if (up) {
      changes = <> The largest rise from {since} was <OrgName data={data} org={up.org} /> ({signed(up.c)}).</>;
    } else if (down) {
      changes = <> The largest fall from {since} was <OrgName data={data} org={down.org} /> ({signed(down.c)}).</>;
    }
  }
  return (
    <>Age-standardized incidence per 100,000 residents. <OrgName data={data} org={top.org} /> had the highest
      rate in {filters.to}, at {lastOf(top.rates).toFixed(1)}.{changes}</>
  );
}

/** Youngest and oldest median age, and the organisms most skewed to women and to men. */
function demographicsLede(data: Dataset, filters: Filters): React.ReactNode {
  const counts = ageCounts(data, filters);
  const f = data.meta.sexes.indexOf('Female');
  const m = data.meta.sexes.indexOf('Male');
  const rows = [...counts.entries()].map(([org, c]) => {
    const n = c.all.reduce((a, b) => a + b, 0);
    const women = f >= 0 ? c.bySex[f].reduce((a, b) => a + b, 0) : 0;
    const men = m >= 0 ? c.bySex[m].reduce((a, b) => a + b, 0) : 0;
    return { org, n, med: medianAge(c.all), female: women + men ? women / (women + men) : NaN };
  }).filter((r) => r.n > 0);
  if (!rows.length) return 'Age and sex of patients with bloodstream infections.';
  const byMed = [...rows].sort((a, b) => a.med - b.med);
  const young = byMed[0];
  const old = byMed[byMed.length - 1];
  let s: React.ReactNode = rows.length > 1
    ? <>Median age at infection ranged from {fmt(young.med)} years for <OrgName data={data} org={young.org} /> to{' '}
      {fmt(old.med)} for <OrgName data={data} org={old.org} />.</>
    : <>Median age at infection was {fmt(young.med)} years.</>;
  // Sex skew only for organisms with enough infections to be stable.
  const big = rows.filter((r) => r.n >= 300 && Number.isFinite(r.female)).sort((a, b) => b.female - a.female);
  if (big.length > 1 && big[0].female > 0.5 && big[big.length - 1].female < 0.5) {
    const w = big[0];
    const man = big[big.length - 1];
    s = <>{s} <OrgName data={data} org={w.org} /> infections were most often in women
      ({Math.round(w.female * 100)}%), <OrgName data={data} org={man.org} /> most often in
      men ({Math.round((1 - man.female) * 100)}%).</>;
  }
  return s;
}

/** Size of the MIC table. */
function resistanceLede(data: Dataset): React.ReactNode {
  const res = data.resistance;
  if (!res || !res.drugs.length) return 'Minimum inhibitory concentrations (MICs) of bloodstream isolates.';
  const micDrugs = res.drugs.filter((d) => d.tested > 0).length;
  const zoneDrugs = res.drugs.filter((d) => (d.zoneTested ?? 0) > 0).length;
  return (
    <>Minimum inhibitory concentrations (MICs) for {res.isolates.toLocaleString('en-CA')} bloodstream isolates
      against {micDrugs} drugs, a median of {fmt(res.medianTested)} drugs per isolate
      {res.zoneIsolates
        ? <>, and Kirby-Bauer disk diffusion zone diameters for {res.zoneIsolates.toLocaleString('en-CA')} isolates
          against {zoneDrugs} drugs.</>
        : '.'}</>
  );
}

/** Overall 30-day mortality, whether it changed, and the range across organisms. */
function mortalityLede(data: Dataset, filters: Filters): React.ReactNode {
  // Like the overall panel, the lede covers every organism whatever is selected.
  const everyone = { ...filters, orgs: [] };
  const all = mortalitySeries(yearly(data, everyone));
  const deaths = all.deaths.reduce((a, b) => a + b, 0);
  const known = all.known.reduce((a, b) => a + b, 0);
  if (!known) return '30-day mortality of patients with bloodstream infections.';
  const rate = (100 * deaths) / known;
  const { fit } = all;
  const trend = !Number.isFinite(fit.p) ? ''
    : fit.p >= 0.05 ? ` and did not change significantly over time (${fitText(fit, fit.p)})`
      : ` and ${fit.slope > 0 ? 'rose' : 'fell'} over time (${fitText(fit, fit.p)})`;
  // Range across organisms with enough known outcomes to be stable.
  const orgs = data.meta.organisms.map((_, o) => o)
    .map((o) => {
      const st = yearly(data, { ...everyone, orgs: [o] });
      const k = st.reduce((a, s) => a + s.known30, 0);
      return { o, k, r: k ? (100 * st.reduce((a, s) => a + s.deaths30, 0)) / k : NaN };
    })
    .filter((x) => x.k >= 100)
    .sort((a, b) => a.r - b.r);
  const range = orgs.length > 1
    ? <> It ranged from {orgs[0].r.toFixed(1)}% for <OrgName data={data} org={orgs[0].o} /> to{' '}
      {orgs[orgs.length - 1].r.toFixed(1)}% for <OrgName data={data} org={orgs[orgs.length - 1].o} />.</>
    : null;
  return <>30-day mortality was {rate.toFixed(1)}%{trend}.{range}</>;
}

function Intro({ data, filters, tab }: { data: Dataset; filters: Filters; tab: Tab }) {
  const lede = useMemo((): React.ReactNode => {
    if (tab === 'resistance') return resistanceLede(data);
    if (tab === 'organisms') return organismsLede(data, filters);
    if (tab === 'demographics') return demographicsLede(data, filters);
    if (tab === 'mortality') return mortalityLede(data, filters);
    if (tab === 'treatment') return treatmentLede(data);
    const stats = yearly(data, filters);
    const first = stats[0];
    const last = stats[stats.length - 1];
    if (!stats.some((s) => s.total)) return '';
    // Rates per 100,000 are off for now; the per-100,000 wording is kept below.
    if (stats.length === 1) {
      return `${last.total.toLocaleString('en-CA')} bloodstream infections in ${last.year}.`;
      // return `${last.total.toLocaleString('en-CA')} bloodstream infections in ${last.year}, or ${fmt(per100k(data, last.year, last.total))} per 100,000 residents.`;
    }
    const a = first.total;
    const b = last.total;
    const trend = `Bloodstream infections ${b >= a ? 'rose' : 'fell'} from ${a.toLocaleString('en-CA')} in ${first.year} to ${b.toLocaleString('en-CA')} in ${last.year} (${signed((b / a - 1) * 100)}).`;
    // const a = per100k(data, first.year, first.total);
    // const b = per100k(data, last.year, last.total);
    // // Phrasing follows the manuscript text; the numbers come from the data.
    // const trend = `Bloodstream infections ${b >= a ? 'rose' : 'fell'} from ${fmt(a)} to ${fmt(b)} per 100,000 residents between ${first.year} and ${last.year} (${signed((b / a - 1) * 100)}).`;
    const orgs = byOrganism(data, filters);
    if (orgs.length <= 1) return trend;
    // orgs is sorted by total over the period, so orgs[0] is the most common overall.
    const top = orgs[0];
    const n = top.counts.reduce((x, y) => x + y, 0);
    const all = stats.reduce((x, y) => x + y.total, 0);
    const leadsEveryYear = stats.every((st, i) => !st.total || orgs.every((o) => o.counts[i] <= top.counts[i]));
    return (
      <>{trend} <OrgName data={data} org={top.org} /> was the most common cause {leadsEveryYear ? 'throughout' : 'overall'},
        at {n.toLocaleString('en-CA')} of {all.toLocaleString('en-CA')} infections ({Math.round((100 * n) / all)}%).</>
    );
  }, [data, filters, tab]);

  return (
    <div className="intro">
      <h1>
        {tab === 'overview' && <>Bloodstream infections in Calgary, <span className="nowrap">{filters.from}-{filters.to}</span></>}
        {tab === 'organisms' && <>Infections by organism, <span className="nowrap">{filters.from}-{filters.to}</span></>}
        {tab === 'demographics' && <>Patient demographics, <span className="nowrap">{data.meta.years[0]}-{data.meta.years[1]}</span></>}
        {tab === 'resistance' && (data.resistance?.zoneIsolates
          ? 'Antimicrobial susceptibility: MICs and zone diameters' : 'Antimicrobial susceptibility: MICs')}
        {tab === 'mortality' && <>Mortality, <span className="nowrap">{filters.from}-{filters.to}</span></>}
        {tab === 'treatment' && 'Antimicrobial treatment'}
      </h1>
      {lede && <p className="lede">{lede}</p>}
    </div>
  );
}

function Footer({ synthetic }: { synthetic?: boolean }) {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <div>
          <h4>About the data</h4>
          Bloodstream isolates from Calgary, with their onset setting. MICs and zone diameters come from separate isolate-level tables with no organism or date, keyed by the de-identified isolate ID.
        </div>
        <div>
          <h4>Methods</h4>
          Each infection is the first isolate of a 30-day episode; polymicrobial episodes are excluded, and a pathogen counts once per patient per year. Hospital-acquired means collected more than 72 hours after admission. The Resistance tab includes every isolate with an MIC or zone diameter, repeat isolates from the same episode included. MICs are in mg/L and Kirby-Bauer zone diameters in mm, as reported, without interpretation.
          {/* Wording follows the laboratory's answers of December 2026 (docs/provenance.md); keep the two in step. */}
          {' '}Each MIC's method comes from the panel the laboratory filed it under, as the laboratory confirmed
          in December 2026: VITEK 2, MicroScan (read by eye, its precursor the Pasco panel included) or Etest.
          The few MICs filed on no panel, or on a disk panel, are &ldquo;Not recorded&rdquo;. Zone diameters are
          shown as disk diffusion, since only a disk test gives one; the laboratory has confirmed this for its
          Kirby-Bauer panels, not yet for the others.
        </div>
        {!synthetic && (
          <div>
            <h4>Data licence</h4>
            The MIC downloads are dedicated to the public domain under CC0 1.0: anyone may copy, adapt and use them,
            commercially too, without asking. Citation is requested, not required. The{' '}
            <a href={LICENCE_URL}>licence and README</a> describes the files and how to cite them.
          </div>
        )}
        {/* Contact is in the site footer below now (Contact page on www.resistancedb.org).
        <div>
          <h4>Contact</h4>
          Lewis Research Group, University of Calgary · <a href="mailto:admin.lrg@ucalgary.ca">admin.lrg@ucalgary.ca</a>
        </div>
        */}
      </div>
    </footer>
  );
}
