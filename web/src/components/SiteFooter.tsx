/**
 * The www.resistancedb.org footer below the dashboard, as on the main site:
 * the name, the group photo, its links and the partners to visit. Links mirror
 * the Squarespace footer; keep them in step when that footer changes. Hidden
 * when the dashboard is embedded in a page of the main site (see lib/embed.ts).
 */
const SITE = 'https://www.resistancedb.org';

const LINKS: [string, string][] = [
  ['ResistanceDB', `${SITE}/home`],
  ['Calgary BSI Cohort', `${SITE}/cbsic`],
  ['Multi-omics Methods', `${SITE}/omics`],
  ['PRIME Consortium', `${SITE}/prime-consortium`],
  ['Software Tools', `${SITE}/software-tools`],
  ['Contact', `${SITE}/contact`],
];

const VISIT: [string, string][] = [
  ['ACAD', 'https://www.albertadiagnostics.ca/'],
  ['ADEPT', 'https://www.albertalabdiagnostics.ca/'],
  ['LRG', 'https://www.lewisresearchgroup.org'],
];

export function SiteFooter() {
  return (
    <footer className="site-footer">
      {/* The curved top edge, as the main site's footer. */}
      <svg className="site-footer-edge" viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0,4 L0,3.6 Q50,2.6 100,0 L100,4 Z" />
      </svg>
      <div className="site-footer-inner">
        <a href={SITE} className="site-footer-name">ResistanceDB</a>
        {/* The photo and the links wrap below the name together, then the links below the photo. */}
        <div className="site-footer-rest">
          <div className="site-footer-photo">
            <img src={`${import.meta.env.BASE_URL}brand/team-photo.jpg`}
              alt="The ResistanceDB team at a retreat in the mountains" loading="lazy" />
          </div>
          <div className="site-footer-cols">
            <nav className="site-footer-col" aria-label="Links">
              <h2>Links</h2>
              {LINKS.map(([label, href]) => <a key={label} href={href}>{label}</a>)}
            </nav>
            <nav className="site-footer-col" aria-label="Visit">
              <h2>Visit</h2>
              {VISIT.map(([label, href]) => <a key={label} href={href}>{label}</a>)}
            </nav>
          </div>
        </div>
      </div>
    </footer>
  );
}
