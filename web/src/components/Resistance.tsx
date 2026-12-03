import { useMemo, useState } from 'react';
import type { Dataset, MicDrug } from '../types';
import { ChartFrame } from './charts';
import { countAxis, micBars, RARE } from '../lib/mic';

interface Props {
  data: Dataset;
  selected: number | null;
  onSelect: (drug: number) => void;
}

/**
 * MICs from the organism-free MIC table: one row per isolate, its de-identified
 * isolate_id and MICs only, with no organism, interpretation or date. Everything here pools all
 * isolates tested against a drug, whatever the species.
 */
export function Resistance({ data, selected, onSelect }: Props) {
  const res = data.resistance;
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
          <h2 id="mic-h">MICs by drug</h2>
          <p>
            Isolates with an MIC for each drug, and the lowest and highest MIC reported, in mg/L. Select a drug
            to see its distribution.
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
            <h2 id="dist-h">{drug.name}</h2>
            <p className="num block-caption">
              MIC distribution of {drug.tested.toLocaleString('en-CA')} isolates, in mg/L.
            </p>
            <MicChart drug={drug} />
          </div>
        </div>
        <div className="table-scroll mic-table-wrap">
          <table className="mic-table">
            <thead>
              <tr>
                <th scope="col">Drug</th>
                <th scope="col" className="num">Isolates</th>
                <th scope="col" className="num">Range</th>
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
                  <td className="num">{d.tested.toLocaleString('en-CA')}</td>
                  <td className="num mic-range">{d.dist[0][0]} to {d.dist[d.dist.length - 1][0]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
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
        Download {drug.abbr} MICs (CSV)
      </a>
    </div>
  );
}

/**
 * Isolates at each MIC, lowest to highest, grouped for reading (lib/mic.ts):
 * the download keeps every MIC as reported.
 */
function MicChart({ drug }: { drug: MicDrug }) {
  const [hover, setHover] = useState<number | null>(null);
  const bars = useMemo(() => micBars(drug.dist), [drug]);
  const n = bars.length;
  const axis = countAxis(Math.max(...bars.map((b) => b.count)));
  let run = 0;
  const cum = bars.map((b) => (run += b.count) / drug.tested);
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
          label={`Bar chart of isolates by MIC for ${drug.name}: ${bars.map((b) => `${b.label} ${b.count}`).join(', ')}.`}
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
                <div className="tooltip num" style={{
                  left: `${((hover! + 0.5) / n) * 100}%`,
                  transform: `translateX(${hover! > n / 2 ? 'calc(-100% - 12px)' : '12px'})`,
                }}>
                  <strong>{h.label} mg/L</strong>
                  <span>{h.count.toLocaleString('en-CA')} isolates ({((100 * h.count) / drug.tested).toFixed(1)}%)</span>
                  <span>At or below: {(100 * cum[hover!]).toFixed(1)}%</span>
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
    </>
  );
}
