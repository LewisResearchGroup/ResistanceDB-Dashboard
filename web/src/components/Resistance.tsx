import { Fragment, useMemo, useState } from 'react';
import type { Dataset, MicDrug } from '../types';
import { ChartFrame, tooltipAt } from './charts';
import { barShare, countAxis, micBars, RARE, zoneBars } from '../lib/mic';
import { LICENCE_URL } from '../lib/url';

interface Props {
  data: Dataset;
  selected: number | null;
  onSelect: (drug: number) => void;
}

/**
 * MICs and Kirby-Bauer zone diameters from the organism-free isolate tables:
 * one row per isolate, its de-identified isolate_id and results only, with no
 * organism, interpretation or date. Everything here pools all isolates tested
 * against a drug, whatever the species.
 */
export function Resistance({ data, selected, onSelect }: Props) {
  const res = data.resistance;
  // Which distribution the selected drug shows, where it has both.
  const [measure, setMeasure] = useState<Measure>('mic');
  if (!res || !res.drugs.length) {
    return (
      <p className="empty">
        No MIC table was supplied. Put it in <code>data/mic-isolates.csv</code> and run <code>make aggregate</code>.
      </p>
    );
  }
  const fallback = Math.max(0, res.drugs.findIndex((d) => d.name === 'Ceftriaxone'));
  const current = selected !== null && res.drugs[selected] ? selected : fallback;
  const drug = res.drugs[current];
  const hasZones = res.drugs.some((d) => (d.zoneTested ?? 0) > 0);
  // A drug with only one of the two shows that one.
  const shown: Measure = !drug.tested ? 'zone' : !drug.zoneTested ? 'mic' : measure;
  // Where the chart sits above the table (too narrow for both side by side), a
  // tap far down the table leaves it off screen: bring it back into view. Beside
  // the table it stays in view by itself, so nothing moves.
  const select = (i: number) => {
    onSelect(i);
    const chart = document.querySelector('.mic-detail-inner');
    if (chart && chart.getBoundingClientRect().top < 0) chart.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <section className="block" aria-labelledby="mic-h">
      <div className="block-head">
        <div className="block-intro">
          <h2 id="mic-h">{hasZones ? 'Results by drug' : 'MICs by drug'}</h2>
          <p>
            {hasZones
              ? <>Isolates with an MIC (in mg/L) and with a Kirby-Bauer zone diameter (in mm) for each drug. Select a
                drug to see its distribution.</>
              : <>Isolates with an MIC for each drug, and the lowest and highest MIC reported, in mg/L. Select a drug
                to see its distribution.</>}
            {/* Real data only: a synthetic release has no licence file. */}
            {!data.resistance?.synthetic && <> The downloads are in the public domain (CC0): see
              the <a href={LICENCE_URL}>licence and README</a>.</>}
          </p>
        </div>
      </div>
      <div className="mic-layout">
        {/* First, so that where the two do not fit side by side the chart wraps above the
            table; the row is reversed to keep the table on the left when they do. */}
        <div className="mic-detail">
          <div className="mic-detail-inner">
            <div className="mic-detail-head">
              <div className="eyebrow muted">Selected</div>
              <Download data={data} drug={drug} />
            </div>
            {/* The drug, and beside it (below where there is no room) MIC or zone diameter. */}
            <div className="mic-title">
              <h2 id="dist-h">{drug.name}</h2>
              {drug.tested > 0 && (drug.zoneTested ?? 0) > 0 && (
                <div className="segmented" role="group" aria-label="Distribution">
                  <button type="button" aria-pressed={shown === 'mic'} onClick={() => setMeasure('mic')}>MIC</button>
                  <button type="button" aria-pressed={shown === 'zone'} onClick={() => setMeasure('zone')}>Zone diameter</button>
                </div>
              )}
            </div>
            {shown === 'mic' ? (
              <>
                <p className="num block-caption">
                  MIC distribution of {drug.tested.toLocaleString('en-CA')} isolates, in mg/L.
                </p>
                <Methods counts={drug.methods?.mic} keyed={!!drug.distMethods?.length} />
                <MicChart drug={drug} />
              </>
            ) : (
              <>
                <p className="num block-caption">
                  Kirby-Bauer zone diameters of {(drug.zoneTested ?? 0).toLocaleString('en-CA')} isolates, in mm.
                </p>
                <Methods counts={drug.methods?.zone} />
                <ZoneChart drug={drug} />
              </>
            )}
          </div>
        </div>
        <div className="table-scroll mic-table-wrap">
          <table className="mic-table">
            <thead>
              <tr>
                <th scope="col">Drug</th>
                <th scope="col" className="num">{hasZones ? 'MICs' : 'Isolates'}</th>
                {hasZones && <th scope="col" className="num">Zones</th>}
                {!hasZones && <th scope="col" className="num">Range</th>}
              </tr>
            </thead>
            <tbody>
              {res.drugs.map((d, i) => (
                // The whole row selects the drug; the button keeps it reachable by keyboard
                // (its click bubbles up to the row).
                <tr key={d.name} className={i === current ? 'mic-row mic-row-selected' : 'mic-row'} onClick={() => select(i)}>
                  <th scope="row">
                    <button type="button" className="mic-drug" aria-pressed={i === current}>
                      {d.name} <abbr className="muted" title={d.name}>{d.abbr}</abbr>
                    </button>
                  </th>
                  <td className="num">{d.tested ? d.tested.toLocaleString('en-CA') : <span className="muted">–</span>}</td>
                  {hasZones && (
                    <td className="num">{d.zoneTested ? d.zoneTested.toLocaleString('en-CA') : <span className="muted">–</span>}</td>
                  )}
                  {/* With zones, the two counts only: the ranges are in each drug's chart. */}
                  {!hasZones && <td className="num mic-range">{d.dist[0][0]} to {d.dist[d.dist.length - 1][0]}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

type Measure = 'mic' | 'zone';

/** Each method's colour in the MIC chart (styles.css), in pipeline/resistance.py METHODS order. */
/** The drug whose VITEK 2 MICs are on a summed scale (pipeline/resistance.py SUMMED_DRUG). */
const SUMMED_DRUG = 'Trimethoprim-sulfamethoxazole';

const METHOD_COLOR: Record<string, string> = {
  'VITEK 2': 'var(--m-vitek)', MicroScan: 'var(--m-microscan)', Etest: 'var(--m-etest)',
  'Disk diffusion': 'var(--accent)', 'Not recorded': 'var(--m-none)',
};
const METHOD_ORDER = Object.keys(METHOD_COLOR);
const byOrder = (a: [string, number], b: [string, number]) => METHOD_ORDER.indexOf(a[0]) - METHOD_ORDER.indexOf(b[0]);

/**
 * How the selected drug's measurements were made: each method and its count,
 * in the order given. `keyed`: the chart is coloured by method, so each method
 * shows its colour and the line is the chart's legend.
 */
function Methods({ counts, keyed = false }: { counts?: [string, number][]; keyed?: boolean }) {
  if (!counts || !counts.length) return null;
  const total = counts.reduce((sum, [, n]) => sum + n, 0);
  return (
    <p className={`footnote num mic-methods${keyed ? ' mic-methods-keyed' : ''}`}>
      {total.toLocaleString('en-CA')} measurement{total === 1 ? '' : 's'}, by method:{' '}
      {counts.map(([m, n], i) => (
        // The separator outside the method, so a long line wraps between methods.
        <Fragment key={m}>
          {i > 0 && ' · '}
          <span>
            {keyed && <i style={{ background: METHOD_COLOR[m] }} aria-hidden="true" />}
            {m} {n.toLocaleString('en-CA')}
          </span>
        </Fragment>
      ))}
    </p>
  );
}

function Download({ data, drug }: { data: Dataset; drug: MicDrug }) {
  // A synthetic file says so in its name, so it is not mistaken for real data.
  const name = drug.file.replace(/^mic\//, 'mic-').replace(/\.csv$/, data.resistance?.synthetic ? '-synthetic.csv' : '.csv');
  return (
    <div className="download">
      <a className="button-outline" href={`${import.meta.env.BASE_URL}data/${drug.file}`} download={name}>
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <path d="M8 2v8m0 0L4.5 6.5M8 10l3.5-3.5M2.5 11v2.5h11V11" fill="none" stroke="currentColor"
            strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        Download {drug.abbr} {drug.zoneTested ? 'results' : 'MICs'} (CSV)
      </a>
    </div>
  );
}

/**
 * Isolates at each zone diameter, smallest to largest, grouped for reading as
 * the MICs are (lib/mic.ts): the download keeps every diameter as reported.
 */
function ZoneChart({ drug }: { drug: MicDrug }) {
  const [hover, setHover] = useState<number | null>(null);
  const bars = useMemo(() => zoneBars(drug.zoneDist ?? []), [drug]);
  const total = drug.zoneTested ?? 0;
  const n = bars.length;
  if (!n) return null;
  const axis = countAxis(Math.max(...bars.map((b) => b.count)));
  let run = 0;
  const cum = bars.map((b) => (run += b.count) / total);
  const grouped = bars.some((b) => b.reported.length > 1);
  const h = hover === null ? null : bars[hover];

  return (
    <>
      {/* Room under the plot for the longest upright label (about 7 px per character). */}
      <div className="chart-pad chart-pad-vertical-x"
        style={{ paddingBottom: 24 + 7 * Math.max(...bars.map((b) => b.label.length)) }}>
        <ChartFrame
          verticalX
          height={260}
          label={`Bar chart of isolates by zone diameter in mm for ${drug.name}: ${bars.map((b) => `${b.label} ${b.count}`).join(', ')}.`}
          yTicks={axis.ticks.map((v) => ({ label: v.toLocaleString('en-CA'), frac: v / axis.top }))}
          xTicks={bars.map((b, i) => ({ label: b.label, frac: (i + 0.5) / n }))}
          overlay={(
            <div className="mic-bars" onPointerLeave={() => setHover(null)}>
              {bars.map((b, i) => (
                <div key={b.label} className="mic-slot" onPointerEnter={() => setHover(i)}>
                  <div className={`mic-bar${hover === i ? ' mic-bar-hover' : ''}`} style={{ height: `${(b.count / axis.top) * 100}%` }} />
                </div>
              ))}
              {h && (
                <div className="tooltip num" style={tooltipAt((hover! + 0.5) / n)}>
                  <strong>{h.label} mm</strong>
                  <span>{h.count.toLocaleString('en-CA')} isolates ({((100 * h.count) / total).toFixed(1)}%)</span>
                  <span>At or below: {(100 * cum[hover!]).toFixed(1)}%</span>
                  {h.reported.length > 1 && <span className="muted">Reported as {h.reported.join(', ')} mm</span>}
                </div>
              )}
            </div>
          )}
        >
          {null}
        </ChartFrame>
      </div>
      {grouped && (
        <p className="footnote">
          For reading, neighbouring diameters with few isolates are grouped; the download keeps every zone
          diameter as reported.
        </p>
      )}
    </>
  );
}

/**
 * Isolates at each MIC, lowest to highest, grouped for reading (lib/mic.ts):
 * the download keeps every MIC as reported.
 */
function MicChart({ drug }: { drug: MicDrug }) {
  const [hover, setHover] = useState<number | null>(null);
  const bars = useMemo(() => micBars(drug.dist, RARE, drug.distMethods ?? []), [drug]);
  const n = bars.length;
  const axis = countAxis(Math.max(...bars.map((b) => b.count)));
  const grouped = bars.some((b) => b.reported.length > 1);
  const h = hover === null ? null : bars[hover];
  const hs = h && barShare(drug.dist, h);

  return (
    <>
      {/* Room under the plot for the longest upright label (about 7 px per character). */}
      <div className="chart-pad chart-pad-vertical-x"
        style={{ paddingBottom: 24 + 7 * Math.max(...bars.map((b) => b.label.length)) }}>
        <ChartFrame
          verticalX
          height={260}
          label={`Bar chart of isolates by MIC for ${drug.name}: ${bars.map((b) => `${b.label} ${b.count}${
            b.byMethod.length ? ` (${[...b.byMethod].sort(byOrder).map(([m, k]) => `${m} ${k}`).join(', ')})` : ''}`).join(', ')}.`}
          yTicks={axis.ticks.map((v) => ({ label: v.toLocaleString('en-CA'), frac: v / axis.top }))}
          xTicks={bars.map((b, i) => ({ label: b.label, frac: (i + 0.5) / n }))}
          overlay={(
            <div className="mic-bars" onPointerLeave={() => setHover(null)}>
              {bars.map((b, i) => (
                <div key={b.label} className="mic-slot" onPointerEnter={() => setHover(i)}>
                  {b.byMethod.length ? (
                    // Stacked by method, bottom up in METHODS order.
                    <div className={`mic-bar mic-stack${hover === i ? ' mic-stack-hover' : ''}`}
                      style={{ height: `${(b.count / axis.top) * 100}%` }}>
                      {[...b.byMethod].sort(byOrder).map(([m, k]) => (
                        <div key={m} className="mic-seg" style={{ height: `${(100 * k) / b.count}%`, background: METHOD_COLOR[m] }} />
                      ))}
                    </div>
                  ) : (
                    <div className={`mic-bar${hover === i ? ' mic-bar-hover' : ''}`} style={{ height: `${(b.count / axis.top) * 100}%` }} />
                  )}
                </div>
              ))}
              {h && (
                <div className="tooltip num" style={tooltipAt((hover! + 0.5) / n)}>
                  <strong>{h.label} mg/L</strong>
                  <span>{h.count.toLocaleString('en-CA')} isolates ({((100 * h.count) / drug.tested).toFixed(1)}%)</span>
                  {h.byMethod.length > 1 && [...h.byMethod].sort(byOrder).map(([m, k]) => (
                    <span key={m} className="tooltip-method">
                      <i style={{ background: METHOD_COLOR[m] }} aria-hidden="true" />{m}: {k.toLocaleString('en-CA')}
                    </span>
                  ))}
                  {h.byMethod.length === 1 && <span>{h.byMethod[0][0]}</span>}
                  {hs && <span>{hs.kind === 'atOrBelow' ? 'At or below' : 'At or above'} {hs.shown} mg/L: {(100 * hs.share).toFixed(1)}%</span>}
                  {h.reported.length > 1 && <span className="muted">Reported as {h.reported.join(', ')}</span>}
                </div>
              )}
            </div>
          )}
        >
          {null}
        </ChartFrame>
      </div>
      {grouped && (
        <p className="footnote">
          For reading, readings between doubling dilutions are rounded up and values under {RARE * 100}% of
          isolates are grouped; the download keeps every MIC as reported.
        </p>
      )}
      {drug.name === SUMMED_DRUG && (
        <p className="footnote">
          VITEK 2 MICs of 10 and above are the sum of the two drugs (≤20 is 1/19); Etest and MicroScan
          MICs are the trimethoprim part. All are shown as reported.
        </p>
      )}
    </>
  );
}
