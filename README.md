# ResistanceDB Dashboard

A static dashboard for the Calgary Bloodstream Infection Cohort (CBSIC):
incidence, organisms, seasonality and antimicrobial susceptibility of
bloodstream isolates in Calgary.

It replaces the Dash app in
[LSARP-APL-BSI-Dashboard](https://github.com/marioernestovaldes/LSARP-APL-BSI-Dashboard),
which stays as the baseline until this version covers everything.

## How it works

```
data/ (row-level, git-ignored)
  ──►  pipeline/cohort.py      manuscript methods
  ──►  pipeline/aggregate.py   summary counts, MIC and zone distributions
  ──►  pipeline/release.py     keeps only what is approved for publication
  ──►  release/                committed: resistancedb.json + one download per drug
  ──►  web/ (React, static)    published on GitHub Pages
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
  column). Kirby-Bauer zone diameters (mm) come in a second table of the same
  shape. The charts use one value per isolate and drug (the higher MIC, the
  smaller zone, where it was measured more than once). The Resistance tab
  offers the selected drug's results as a download with **one row per
  measurement** (the drug's ID column, `mic`, `zone_mm`, `method`, `note`), built
  from a third table that keeps every measurement, repeats included. The
  method (VITEK 2, MicroScan, Etest, disk diffusion) comes from the panel the
  lab filed the result under; see [docs/provenance.md](docs/provenance.md).
  The downloads never hold `isolate_id`: each isolate gets a separate random
  ID in each drug's file (`pipeline/drug_ids.py`), so the files cannot be
  joined to each other or to the genomes. The only link is the private
  crosswalk. Each file and its ID column are named exactly as the drug's
  column in that crosswalk (`Fusidic Acid.csv`, column `Fusidic Acid`), so
  whoever holds the crosswalk joins the two on that name.
- **Only an approved release is published.** The real data's summary is cut
  down to what the visible tabs need (`pipeline/release.py`) and committed in
  `release/`; every other field stays in the file with no value. See
  [What is published](#what-is-published).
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
`meta.synthetic` and `resistance.synthetic` in the summary); the published
site uses the real release, so the note does not show there. To run the site
locally on exactly what is published instead:

```bash
make use-release   # checks release/ and copies it into web/public/data/
make dev
```

## Using the real cohort

The real data come from two sources, both outside this repository:

- the APL/AHS outcomes table, for the Overview:
  `make cohort-apl OUTCOMES=/path/to/..._Outcomes_and_SeverityScores.csv`
  writes `data/apl-cohort.parquet` (`pipeline/apl_cohort.py`);
- the de-identified APL genomics export (`ast_results`, `isolates`), for the
  Resistance tab: `make mic-apl APL=/path/to/deidentified` writes
  `data/apl-mic-isolates.csv` and `data/apl-zone-isolates.csv`
  (`pipeline/apl_mic.py`). Use the `deidentified/` folder only: its
  `isolate_id` codes are the ones in the crosswalk (`DRUG_IDS`).

Then `make release-apl` builds `release/` from them (see
[Deploying](#deploying)), and `make aggregate-apl` builds a full local summary
(everything, not only the release) in `web/public/data/` for checking.

The generic file names the pipeline reads (for any other source) are, in
`data/` (git-ignored):

- `data/APL-dashboard-data.parquet`: deidentified isolates, one row per
  isolate, with the columns in [docs/data-requirements.md](docs/data-requirements.md)
- `data/population.parquet`: `DATE`, `CALGARY_POPULATION` (optional while
  rates per 100,000 are off)
- `data/mic-isolates.csv`: the MIC table, `isolate_id` plus one MIC column
  per drug and no other column; `make mic-apl APL=/path/to/deidentified` builds it from the
  APL genomics AST export
- `data/zone-isolates.csv` (optional): Kirby-Bauer zone diameters, the same
  shape with whole millimetres; `make mic-apl` writes it next to the MIC table

The APL tables above live next to these under their own names, so the two
never mix: `make aggregate` builds the summary from the generic (mock) files,
`make aggregate-apl` and `make release-apl` from the APL ones.

```bash
make aggregate   # writes web/public/data/resistancedb.json from the generic files
make build       # writes web/dist/
```

For the two tabs shown now, the cohort extract needs only the columns in
[docs/data-requirements.md](docs/data-requirements.md#minimum-extract-current-dashboard-overview-and-resistance):
the cohort steps and acquisition. Age, sex, month and mortality are optional;
the pipeline uses them when they are present. Drug columns in it are ignored.

## Deploying

The site is live at https://dashboard.resistancedb.org/, served by GitHub
Pages. The site's data are the committed release in `release/`: the summary
(`resistancedb.json`) and one download per drug (`mic/<Drug>.csv`: the drug's ID column, `mic`,
`zone_mm`, `method`, `note`, one row per measurement), with readable
copies of the same tables in `release/tables/` for review.
[pipeline/release.py](pipeline/release.py) decides what is in it; everything
else keeps its place in the summary with no value (`null`), to be filled in by
later releases. To make a new release from the real data in `data/`:

```bash
make release-apl                  # rewrites release/
uv run python -m pipeline.release # checks it holds only released data
```

then review `release/tables/` (and the site, with `make use-release` and
`make dev`) and commit. Every push to `main` runs
`.github/workflows/pages.yml`, which runs the tests and that check
(`make use-release`), puts the summary and the downloads into the site,
checks the layout at 27 phone, tablet
and laptop sizes and every width in between in Chrome's and Safari's engines
(`make screens`), and publishes `web/dist/`. Any failure stops the deploy.
Row-level data (`data/`) are git-ignored and never published.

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

## What is published

Decided on 2026-12-03, for the first real-data release. Public, in git and on
the site, as is (no small-cell suppression):

| Table | Contents |
| --- | --- |
| Infections | counts by year, organism and onset (cells can be 1) |
| Labels and totals | years, the 16 organisms and their Gram groups, onsets, patients |
| MIC summary and distribution | per drug: isolates with an MIC, and isolates at each MIC |
| Zone summary and distribution | per drug: isolates with a Kirby-Bauer zone, and isolates at each diameter (mm) |
| Methods | per drug: MIC and zone measurements counted by method ([docs/provenance.md](docs/provenance.md)) |
| Downloads (`release/mic/<Drug>.csv`) | per drug, one row per measurement: a column named after the drug (the isolate's ID for that drug only), `mic` or `zone_mm`, `method`, and `note` (the isolate's measurement count, where more than one) |

Everything else in the summary is `null` (or an empty list for a whole table):
sex, age band and 30-day outcome in the infections table, the cohort steps
other than `patients`, and the population, season, age, treatment and
incidence tables.

The patient count (22,684) is taken from the cohort before it is limited to
2006-2022 (`pipeline/cohort.py`), so it includes three patients whose only
qualifying infection was in 2005: counted from the 25,011 infections shown,
it is 22,681. Kept as is on 2026-12-04; to make it match, count patients after
`prepare` in `pipeline/aggregate.py`.

Notes on the isolate-level downloads:

- One row per measurement (decided 2026-12-07): each row holds an MIC or a
  zone diameter, never both, since they are separate tests. An isolate
  measured more than once for a drug has a row per measurement, identical
  repeats included, and each of its rows has a `note` such as
  `2 measurements: 1 MIC, 1 zone`; the note is empty for an isolate measured
  once. The release check refuses any other text in it, and a count that does
  not match the isolate's rows; `--release` stops if the measurement table
  is missing. 7,975 isolate-drug pairs have a note: 7,048 an MIC and a zone,
  887 two MICs (682 of them different, mostly an automated MIC and a
  gradient strip), and the rest two or more zones or three or more
  measurements. Two of the identical zone
  repeats are one amoxicillin-clavulanate disk the lab reported under both
  its IV and oral names.
- Each row's `method` is one of VITEK 2, MicroScan, Etest, Disk diffusion
  or Not recorded (added 2026-12-09, from the laboratory's answers of
  2026-12-08; rules and open points in [docs/provenance.md](docs/provenance.md)).
  The release check refuses any other value.
- Trimethoprim-sulfamethoxazole MICs are kept as reported (decided
  2026-12-10), but VITEK 2 writes the two drugs' sum (`<=20` is 1/19) where
  Etest and MicroScan write the trimethoprim part (`1`). The 24,618 summed
  VITEK 2 MICs (`<=10` to `>=320`) say so in their note: "VITEK 2 sum of
  trimethoprim + sulfamethoxazole", after the
  measurement count if there is one; the release check wants it on exactly
  those rows. Three VITEK 2 values already on the trimethoprim scale (`<=0.5`,
  `>2`) carry no such note. The chart and MIC tables still mix the two scales.
- The charts still count one value per isolate (the higher MIC, the smaller
  zone), so their totals are isolates, not measurements. Each MIC bar is
  split by the method of the MIC it counts for each isolate (VITEK 2 first
  where two methods gave the same value; `distMethods` in the summary,
  `release/tables/mic_distribution_by_method.csv`). Whether they should
  count every measurement is open.
- `isolate_id` is the code of the de-identified APL export (`I` and six
  digits), not the lab's accession; the codes are in no particular order
  (they do not follow the accessions). The crosswalk to accessions stays
  private.
- No download holds `isolate_id`. Since 2026-12-11 each (isolate, drug) pair
  has its own random ID: the drug's three-letter code and six random
  digits from `secrets` (`AMK048213`; ceftolozane-tazobactam, `C/T` on the
  site, uses `CZT`), and each file is ordered by it, so one drug's results
  cannot be joined to another's or to the genomes. The IDs are kept as one
  column per drug, named as the drug (`Amikacin`, ...), in the private crosswalk
  (`APL_Genomics/private/id_crosswalk.csv`, `make release-apl
  DRUG_IDS=...`), so rebuilds keep them; `pipeline/release.py` refuses a
  release with an ID that is not the file's drug's, or rows out of ID order.
  Each download and its ID column carry the same name as that crosswalk
  column (`Amikacin.csv`, column `Amikacin`), so they join without renaming.
  `isolate_id` stays the internal key: it joins the de-identified tables
  (genomes, AST results) and groups an isolate's measurements in the
  pipeline, and is never published.
  Until then every file held the same `isolate_id`; those files were removed
  from the repository's history on 2026-12-11 (with the old deploy runs), so
  no published commit holds them.
  Checked against the crosswalk: matching IDs across drugs by what the files
  still show (each ID's methods and measurement count) gives 62 guesses over
  all drug pairs, 10 of them right, with no way to tell which.
- Licence: the site's footer states that the public datasets are under
  CC0 1.0, with a link to it. No licence file is published with the
  downloads.

To publish more later (for example sex, age or 30-day mortality), get it
approved, then: supply it in the extract, add it to `RELEASED_CUBE`,
`RELEASED_COHORT` or the label and table lists in `pipeline/release.py`, add
it to `tables()` there so it shows in `release/tables/` for review, show the
tab that uses it (`VISIBLE_TABS`), and run `make release-apl`. The release
check refuses anything not listed, so nothing is published by accident.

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
| `pipeline/release.py` | what is published, and the check the deploy runs |
| `pipeline/resistance.py` | MIC and zone tables: rules, summaries, downloads |
| `pipeline/apl_mic.py`, `apl_cohort.py` | the real data from the APL exports |
| `pipeline/mock_data.py` | synthetic cohort generator |
| `release/` | the published data (committed) |
| `tests/screens.py` | layout check at every screen width (`make screens`) |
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
incidence by age and sex, as in manuscript Figure 3), Resistance (per drug,
isolates with an MIC and with a Kirby-Bauer zone diameter, the MIC or zone
distribution of the selected drug, rare values grouped for reading, and its
isolate-level results as a download), Mortality
(30-day mortality by year with trend lines, as in manuscript Figure 6C) and
Treatment (treatment by day and in the first 72 hours, as in manuscript
Figure 6A-B). Each tab shows only the filters it uses; filters are kept in the
URL so views can be shared as links.

Open questions about the real data (first release):

- 2022 may be a partial year; the Overview's "rose ... to 2022" would then
  understate the trend.
- The Overview counts 25,011 infections; the cohort total is 25,014 (3 are
  dropped for a missing month or falling outside 2006-2022).
- The MIC and zone isolates (30,305 and 12,526; 30,430 in all) come from the
  APL export, which has no patient or date: every isolate of the bloodstream
  genomics collection, 2006-2022, with an MIC or zone. Since 2026-12-10 the
  index and companion flags are not applied (before, only the 26,999 index,
  non-companion isolates were kept): the Resistance tab is about having
  susceptibility data, not about the infection cohort. So it includes repeat
  isolates from the same infection, each its own isolate; nothing in the
  release links them. The organism is not used to
  select them: the collection is almost entirely the 16 study pathogens (about
  100 others, mostly S. lugdunensis, are included), and the PathNet Classic
  rows (2006 to late 2009) have no `ORG_LONG_NAME`, so selecting on it had
  left out those years (4,430 isolates, until 2026-12-07). They are not one
  per patient and year, so they do not match the Overview's cohort exactly.
- PathNet Classic (2006-2009) filed the Vitek ceftriaxone MIC as "CEFTRIAXONE
  SCREEN" (full dilution series, `<=1` to `>=64`) and left the plain
  Ceftriaxone line as `CODE N/A`; it is mapped to Ceftriaxone, which until
  2026-12-07 had almost no MICs for 2006-2009 (about 2,050 recovered).
- The APL source file `QC_genomics_NOT_PASS.csv` had every PathNet Classic
  test row shifted three columns. Its `_revised` copy (2026-12-07) moves them
  back without changing any value, and the de-identified export was rebuilt
  from it (same `isolate_id`s, same crosswalk). While the organism filter kept
  PathNet Classic out, only one isolate depended on it; now 362 published
  isolates do (4,899 MICs and 97 zones that the shifted rows had lost).
- PathNet Classic (2006-2009) reports some gradient-strip MICs rounded
  (0.02, 0.09 where Millennium has 0.023, 0.094), so a few drugs show both as
  separate values; its missing leading zeros (`<=.5`) are added. Its zone
  diameters carry a `K` (or `V`) prefix (`K25`), which is removed; until
  2026-12-07 they were all dropped (1,249 zones, mostly beta-streptococcus
  erythromycin and clindamycin).
- Zone entries dropped: 38 that are not a measurement (`DNR`, `CODE N/A`,
  `N`, `P`, ...) and 8 under 6 mm (smaller than the disk, so entry errors).
  The build log lists them. Three MICs one PathNet Classic isolate had in
  the zone column (`V.12`, `V.06`, `V.5`, on a beta-streptococcus disk panel)
  were moved to the MIC column in the source on 2026-12-09 and are now
  published as MICs, method "Not recorded".
- Amoxicillin-clavulanate: from 2021 the lab reports it as "(PO)" (the Vitek
  MIC, judged for oral use) and "(IV)" (a disk zone, judged for IV use). Both
  are merged into one drug (decided 2026-12-07): the "(PO)" MIC continues the
  2006-2021 MIC series, and nearly all its zones (about 1,121 of 1,147) are
  the 2021-2022 IV disk. So from 2021 an isolate's download rows can hold an
  oral MIC and an IV zone that the lab called differently (one isolate: MIC
  4, S for oral; 20 mm, R for IV). The values are as measured; no S/I/R is published. The
  lab's IV breakpoint is not in the export.
- MICs are published as measured, including results the lab reported no
  category (S/I/R) for: 4,320 of 408,638 (1%). Kept on purpose (decided
  2026-12-07): the values are real measurements, and dropping them would
  favour isolates that had extra tests. Most are the lab holding back a
  category it could not give from the MIC alone, traced in the export:
  - Penicillin, about 1,500: S. aureus at 0.12 or lower with no
    beta-lactamase test. The lab reports S only after a negative
    beta-lactamase test (penicillinase producers can test low), so many of
    these may make penicillinase despite the low MIC.
  - Amoxicillin-clavulanate, 1,380: nearly all ESBL-producing E. coli (1,219
    of the 1,239 blank E. coli are ESBL positive; only 27 ESBL-positive
    isolates have a category), so the lab suppresses this drug for ESBL
    producers.
  - Piperacillin-tazobactam, 485: 450 are E. coli, all of them
    ceftriaxone-resistant (294 ESBL positive), mostly 2010-2014, so a
    selective-reporting rule of those years.
  - The rest (about 370, led by linezolid with 107) are a few dozen per
    drug and were not traced.
- Screens and resistance markers are not published: the cefoxitin screen
  (MRSA), inducible clindamycin (D-test), ESBL, beta-lactamase, vancomycin
  screen (VRE) and high-level gentamicin and streptomycin (enterococci). They
  are positive/negative results, not MICs, so the pipeline drops them; MRSA,
  ESBL or VRE rates would need a new, approved table. One affects a
  published chart: about 870 staphylococci and streptococci have a
  clindamycin MIC of 0.25 or lower but a positive D-test, which the lab
  reported as resistant. The clindamycin MIC chart counts them among the
  low MICs. (The cefoxitin screen does not cause this: the cloxacillin MICs
  published already agree with it.)
- Isolates are not selected by genome QC: every one has a genome, and about
  10% (3,080) have one flagged
  ISSUES rather than PASS (fragmented assembly, low coverage, mixed strains,
  contamination, ...). Their lab results are kept: genome QC judges the
  later sequencing of the biobank copy, not the lab's susceptibility test.
- Some drugs have very few isolates (a handful of MICs or zones); they are
  shown as they are.
- Trimethoprim-sulfamethoxazole MICs mix two scales (combined and
  trimethoprim-only concentrations) as reported.
- Each drug's download is still in `mic/` (`mic/<drug>.csv`), though it now
  holds zone diameters too.

Next: the hidden tabs once their data are approved (see
[What is published](#what-is-published)), day-to-day treatment flows
(Figure 6A), and dark mode. Maintenance: GitHub warns that the workflow's
actions (checkout, setup-node, setup-uv, upload/deploy-pages) run on Node 20,
which it is retiring; move them to their next major versions when available.
