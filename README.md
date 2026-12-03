# ResistanceDB Dashboard

A static dashboard for the Calgary Bloodstream Infection Cohort (CBSIC):
incidence, organisms, seasonality and antimicrobial susceptibility of
bloodstream isolates in Calgary.

It replaces the Dash app in
[LSARP-APL-BSI-Dashboard](https://github.com/marioernestovaldes/LSARP-APL-BSI-Dashboard),
which stays as the baseline until this version covers everything.

## How it works

```
data/*.parquet  ──►  pipeline/cohort.py  ──►  pipeline/aggregate.py  ──►  web/public/data/resistancedb.json  ──►  static site (web/)
 row-level            manuscript methods      Python, runs offline        summary counts only            React, no server code
```

- **The cohort follows the manuscript.** `pipeline/cohort.py` applies the
  steps of its Supplementary Figure S1: AHS linkage, 30-day index isolates,
  monomicrobial episodes, the 16 study pathogens, and one isolate per
  pathogen, patient and year.
- **The synthetic data reproduces the manuscript.** `pipeline/mock_data.py`
  builds random rows that, after that processing, match the manuscript's
  figures (targets in `pipeline/paper_targets.py`, checked by
  `tests/test_paper_targets.py`). [docs/data-requirements.md](docs/data-requirements.md)
  lists the columns the real extract needs and the open questions.

- **The website never receives patient rows from the cohort.** The pipeline
  turns the cohort into count tables (by year, organism, onset, sex and age
  band). The browser filters and charts those counts.
- **MICs are a separate table.** One row per isolate: its de-identified
  `isolate_id` and one MIC column per drug, nothing else (no organism,
  interpretation, patient or date; `pipeline/resistance.py` refuses any other
  column). The website gets each drug's MIC distribution, and the Resistance
  tab offers the selected drug's MICs with `isolate_id` as a download.
  `isolate_id` is the key of the de-identified export, so whoever holds that
  export can link the MICs back to the organism.
- **Hosting is static files.** `make build` produces `web/dist/`, which any web
  server can host. See [deploy/nginx.conf](deploy/nginx.conf) for nginx with
  HTTPS and a password.

## Quick start (synthetic data)

Requires [uv](https://docs.astral.sh/uv/) 0.5+ and Node 20+ (`.nvmrc` pins 22).
Many Linux distributions ship an older Node (Ubuntu 22.04 has 12), so install
one with [nvm](https://github.com/nvm-sh/nvm) first:

```bash
nvm install    # reads .nvmrc; once per machine
nvm use        # once per shell
```

The Makefile stops with a clear message if `node` is older than 20.

```bash
make install   # Python and Node dependencies
make demo      # generate a synthetic cohort and its summary
make dev       # http://localhost:5173
```

Synthetic data are labelled with a short note in the page header (from
`meta.synthetic` and `resistance.synthetic` in the summary).

## Using the real cohort

Put the three files in `data/` (git-ignored):

- `data/APL-dashboard-data.parquet`: deidentified isolates, one row per
  isolate, with the columns in [docs/data-requirements.md](docs/data-requirements.md)
- `data/population.parquet`: `DATE`, `CALGARY_POPULATION` (optional while
  rates per 100,000 are off)
- `data/mic-isolates.csv`: the MIC table, `isolate_id` plus one MIC column
  per drug and no other column; `make mic-apl APL=/path/to/deidentified` builds it from the
  APL genomics AST export

The real tables live next to the mock ones under their own names
(`data/apl-cohort.parquet` from `make cohort-apl`, `data/apl-mic-isolates.csv`
from `make mic-apl`); `make aggregate-apl` builds the summary from them, and
`make aggregate` from the mock files.

Then:

```bash
make aggregate   # writes web/public/data/resistancedb.json
make build       # writes web/dist/
```

For the two tabs shown now, the cohort extract needs only the columns in
[docs/data-requirements.md](docs/data-requirements.md#minimum-extract-current-dashboard-overview-and-resistance):
the cohort steps and acquisition. Age, sex, month and mortality are optional;
the pipeline uses them when they are present. Drug columns in it are ignored.

## Deploying

The site is live at https://dashboard.resistancedb.org/, served by GitHub
Pages. Every push to `main` runs `.github/workflows/pages.yml`, which generates
the synthetic data (`make demo`), runs the tests, checks the layout at 27
phone, tablet and laptop sizes in Chrome's and Safari's engines (`make screens`)
and publishes `web/dist/`. The workflow stops if the summary is not synthetic or
anything runs off the screen. No real data are in the
repository, so none can be published this way.

The domain is a CNAME record for `dashboard` in the resistancedb.org DNS
(Squarespace) pointing to `lewisresearchgroup.github.io`; the organization has
verified `resistancedb.org` for GitHub Pages.

The page carries the www.resistancedb.org menu and footer
(`web/src/components/SiteBar.tsx`, `SiteFooter.tsx`, images in
`web/public/brand/`), so it reads as part of the main site; keep their links in
step with the Squarespace menu. To show the dashboard inside a Squarespace page
instead, see [docs/embedding.md](docs/embedding.md).

[deploy/nginx.conf](deploy/nginx.conf) is an example for serving a build from
your own server instead (basic auth + HTTPS).

## Disclosure control: decide before using real data

The summary still contains small counts. With all filters applied, a cell can
represent one or two patients. Before the real data goes on a server, agree
with the data steward on:

- whether a minimum cell size is needed (and how filtered totals should behave
  when cells are suppressed);
- whether the age bands and monthly table are coarse enough.

Each drug's MICs can be downloaded one row per isolate with its de-identified
`isolate_id`, which links back to the export; confirm that with the data
steward too.

## Development

```bash
make test        # pytest (pipeline) + vitest (web)
cd web && npm run typecheck
make screens     # the built site at 27 screen sizes (make screens-install once first)
```

The layout adapts to the screen by itself (wrapping rows, sizes that scale with
the screen) rather than through rules per width: the only width rules are the
site menu turning into a Menu button and, on phones, which table columns and
labels to leave out. The build targets Safari 12 and later (`vite.config.ts`),
so older iPhones open the site too.

| Path | Contents |
| --- | --- |
| `pipeline/aggregate.py` | parquet → summary JSON |
| `pipeline/mock_data.py` | synthetic cohort generator |
| `pipeline/constants.py` | organisms, drugs, abbreviations, age bands, thresholds |
| `web/src/lib/data.ts` | filtering and aggregation in the browser |
| `web/src/components/` | page sections and charts |
| `web/src/styles.css` | design tokens and layout |

## Status

Shown: Overview and Resistance. Hidden: Organisms, Demographics, Mortality and
Treatment. They are still built and tested; to show one again, add it to
`VISIBLE_TABS` in `web/src/lib/url.ts` and supply its data
(`make mock-data` with `--full` for the synthetic version).

Built: Overview (key figures and the incidence trend by acquisition, filtered
by period and onset), Organisms (age-standardized incidence per pathogen, as
in manuscript Figure 2), Demographics (age at infection, age by sex, and
incidence by age and sex, as in manuscript Figure 3), Resistance (MIC range and
distribution per drug from the organism-free MIC table, with the selected
drug's MICs as a download), Mortality
(30-day mortality by year with trend lines, as in manuscript Figure 6C) and
Treatment (treatment by day and in the first 72 hours, as in manuscript
Figure 6A-B). Each tab shows only the filters it uses; filters are kept in the
URL so views can be shared as links.

Next: day-to-day treatment flows (Figure 6A), dark mode, and the
disclosure-control decisions above.
