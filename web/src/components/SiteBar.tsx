/**
 * The www.resistancedb.org menu above the dashboard, so the dashboard reads as
 * a page of the main site. Links mirror the Squarespace header; keep them in
 * step when that menu changes. Hidden when the dashboard is embedded in a page
 * of the main site, which has its own menu (see lib/embed.ts).
 */
const SITE = 'https://www.resistancedb.org';

const LINKS: { label: string; href: string; current?: boolean }[] = [
  { label: 'Cohort', href: `${SITE}/cbsic` },
  { label: 'Software', href: `${SITE}/software` },
  { label: 'PRIME Consortium', href: `${SITE}/prime-consortium` },
  { label: 'Data Repository', href: `${SITE}/repository` },
  { label: 'Dashboard', href: import.meta.env.BASE_URL, current: true },
];

export function SiteBar() {
  const links = LINKS.map((l) => (
    <a key={l.label} href={l.href} className="site-link" aria-current={l.current ? 'page' : undefined}>{l.label}</a>
  ));
  const request = <a href={`${SITE}/contact`} className="site-button">Request Data</a>;
  return (
    <div className="sitebar">
      <div className="sitebar-inner">
        <a href={SITE} className="site-logo">
          <img src={`${import.meta.env.BASE_URL}brand/resistancedb-logo.png`} alt="ResistanceDB" />
        </a>
        <nav aria-label="ResistanceDB" className="site-nav">
          {links}
          {request}
        </nav>
        {/* Phones: the same links in a menu, behind three bars that turn into
            an X when it is open, as on www.resistancedb.org. */}
        <details className="site-menu">
          <summary aria-label="Menu">
            <span className="burger" aria-hidden="true"><span /><span /><span /></span>
          </summary>
          <div className="site-menu-panel">
            {links}
            {request}
          </div>
        </details>
      </div>
    </div>
  );
}
