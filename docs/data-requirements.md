# Data requirements

What the real cohort extract must contain for the dashboard to reproduce the
manuscript (Westlund et al., Calgary BSI Cohort). Until it is available, the
dashboard runs on synthetic rows calibrated to the manuscript's figures
(`pipeline/mock_data.py`, targets in `pipeline/paper_targets.py`).

The check is `tests/test_paper_targets.py`. It runs the rows through the
manuscript's processing (`pipeline/cohort.py`) and compares the result with
Figure S1, Figure 1A, Figure S3, Figure 3 and Figure 6C. With the real extract,
the same checks show whether our processing matches the authors'.

## Minimum extract (current dashboard: Overview and Resistance)

The dashboard currently shows only the Overview and Resistance tabs. The other
four (Organisms, Demographics, Mortality, Treatment) are hidden but still in
the code. The two tabs need two submissions.

### 1. Cohort extract (Overview), turned into counts

| Column | Used for |
|---|---|
| `COLLECT_DTM`, `YEAR` | 30-day index isolates, one isolate per pathogen, patient and year; the year axis |
| `PATIENT_ID` (de-identified) | index isolates and the per-year step; the patient count on Overview |
| `ORGANISM` | the 16 study pathogens |
| `AHS_MATCHED` | the linkage step |
| `OUTCOME: multiple_organisms` | the monomicrobial step |
| `ACQUISITION` (or `HOSPITAL_ONSET_72H`) | the acquisition split and onset filter on Overview |

The population file (`DATE`, `CALGARY_POPULATION`) is only needed for rates
per 100,000, which are off for now. The website only receives counts built
from these rows.

No resistance results in this extract: drug columns here are ignored, so a
resistance result is never tied to an organism, patient or date. Also not
needed: `GENDER`, `NAGE_YR`, `MONTH`, the mortality columns, and the
age-standardized, age and sex, and treatment tables. Without mortality the
Overview leaves out its 30-day mortality tile. The column list is
`constants.MINIMAL_COLUMNS`.

From the APL/AHS outcomes and severity-scores table, `make cohort-apl
OUTCOMES=/path/to/..._Outcomes_and_SeverityScores.csv` builds this extract
(`pipeline/apl_cohort.py`) with these columns only: `APL: PID` as the patient,
`APL: ORG_LONG_NAME`, `APL: COLLECT_DTM`, `OUTCOME: multiple_organisms` and
`APL: HOSPITAL_ONSET_72`. Every row is AHS-linked. The table has no
healthcare-associated class, so the Overview shows two classes. Rows with no
hospital stay have an empty `multiple_organisms` and count as monomicrobial.
`make aggregate-apl` builds the summary from the real cohort and MIC tables;
`make aggregate` goes back to the mock files.

### 2. MIC table (Resistance), kept at the isolate level

`data/mic-isolates.csv` (or `.parquet`): one row per isolate, its
de-identified `isolate_id`, and one column per drug, named as in
`constants.DRUGS` (for example `Ceftriaxone`), holding the MIC in mg/L as
reported: `<=0.25`, `2`, `>32`. An empty cell means not tested.

| Allowed | Refused (the pipeline stops with an error) |
|---|---|
| `isolate_id` (unique) | organism, genus, group or any other species information |
| drug columns holding MICs | accession, patient or any other identifier |
| | dates or years |
| | S/I/R or any other interpretation |

Interpretations are left out because breakpoints depend on the organism. The
website gets each drug's isolate count and MIC distribution, and one download
per drug with one row per measurement (a column named after the drug holding
the isolate's random ID for that drug only, MIC or zone diameter, the
method, and a note counting the isolate's measurements where it has more than
one, and marking VITEK 2's summed trimethoprim-sulfamethoxazole MICs), from `data/mic-measurements.csv` (`isolate_id`, `drug`, `mic`, `zone_mm`,
`method`: every measurement, repeats kept; the method is one of VITEK 2,
MicroScan, Etest, Disk diffusion or Not recorded, see
[provenance.md](provenance.md)). The measurement table is optional: without
it each isolate's single MIC and zone are the measurements, with no method,
and a release cannot be built. The rules are in `pipeline/resistance.py`.

Kirby-Bauer disk diffusion results come the same way in
`data/zone-isolates.csv` (optional): `isolate_id` and one column per drug,
holding the zone diameter in whole millimetres, from 6 (the disk itself, no
zone) up. The same columns are refused. `make mic-apl` builds it from the
`KB` column of the APL export, dropping values that are not a diameter and
diameters under 6 mm, and keeping the smaller where an isolate has two.

The table has no organism, and `isolate_id`, the key of the de-identified
export (`ast_results` carries `ORG_LONG_NAME`), is not published: each drug's
download gives each isolate a different random ID
(`pipeline/drug_ids.py`), so the files cannot be joined to each other or to
the export.

Which isolates: the same final cohort as the Overview (the steps below). The
provider applies those steps before removing every other column, since the
table has nothing left to apply them with.

From the APL genomics export (`ast_results` and `isolates`), `make mic-apl
APL=/path/to/deidentified` builds this table (`pipeline/apl_mic.py`): every
isolate with an MIC or zone, index or not and whatever its genome QC (the
organism is not read: the export is the
bloodstream genomics collection, already almost entirely the 16 study
pathogens, and its PathNet Classic rows, 2006-2009, have no `ORG_LONG_NAME`),
drugs in `constants.DRUGS` after renaming variants,
screens and flags dropped, the `V` prefix of PathNet Classic results removed,
the higher MIC kept where an isolate has two (every measurement also goes to
`data/apl-measurements.csv` for the downloads). The one-per-patient-and-year
step is not applied: the export has no patient or date.

`make mock-data` writes synthetic versions of both (`--full` adds every
cohort column and table, for the hidden tabs). The synthetic MICs are made up
from synthetic S/I/R results with one generic breakpoint per drug, so their
distributions are not calibrated to anything.

The rest of this document describes the full cohort extract that the hidden
tabs need.

## Processing steps and the columns they need

The steps follow Supplementary Figure S1, in order.

| Step | Figure S1 count | Rule | Columns |
|---|---|---|---|
| Raw isolates | 39,495 | One row per positive blood culture isolate from APL | `PBLC_NBR` (row index) |
| Linked | 35,746 (3,749 dropped) | Matched with AHS health records | `AHS_MATCHED` (bool), or a rule to derive it |
| Index isolates | 32,914 (2,832 dropped) | First isolate of a species per patient; the next counts only after more than 30 days since the last index isolate | `PATIENT_ID`, `ORGANISM`, `COLLECT_DTM` |
| Monomicrobial | 29,648 (3,266 dropped) | Drop isolates from polymicrobial episodes | `OUTCOME: multiple_organisms` (bool) |
| 16 pathogens | 26,049 (3,590 CoNS, 9 unknown) | Keep the 16 study pathogens | `ORGANISM` mapped in `constants.PATHOGEN_OF_ORGANISM` |
| Final | 25,816 in 23,743 patients | First isolate per pathogen, patient and calendar year | `PATIENT_ID`, `YEAR`, `COLLECT_DTM` |

The study ends on 2022-10-14 (`constants.STUDY_END`). Isolates from the last 30
days are excluded from 30-day mortality.

## Columns per dashboard element

| Element | Manuscript source | Columns |
|---|---|---|
| Incidence per 100,000, trend chart | Figure 1A | cohort rows, `YEAR`, population file |
| Acquisition split | Figure S3 | `ACQUISITION`: `Community onset`, `Healthcare-associated` or `Hospital-acquired` |
| Organism filter | Figure 1, S1 | `ORGANISM` |
| Organism cards | Figure 2 | separate table, see below |
| Demographics: age distributions, age by sex | Figure 3A-B | `GENDER`, `NAGE_YR` |
| Demographics: incidence by age and sex | Figure 3C | separate table, see below |
| 30-day mortality, Mortality tab | Figure 6C | `OUTCOME: ThirtyDay_Death`, `COLLECT_DTM` |
| Treatment tab | Figure 6A-B | two separate tables, see below |
| Resistance tab | Figure 4 (MICs instead of S/I/R) | the separate MIC table above, not this extract |

Age-standardized incidence file (`data/age-standardized-incidence.csv` or
`.parquet`): a `YEAR` column plus one column per pathogen holding the
age-standardized BSI incidence rate per 100,000 residents (2011 Canadian
standard population), as plotted in Figure 2. Column names may be the short
keys (`E. coli`, `GAS`) or the full names (`Escherichia coli`). The dashboard
shows these values as given. The synthetic file holds the Figure 2 values read
by eye.

Incidence by age and sex file (`data/age-sex-incidence.csv` or `.parquet`),
long format with columns `YEAR`, `ORGANISM`, `AGE_GROUP` (for example `65+`,
`40-64`), `SEX` (`Female` or `Male`) and `RATE`, the incidence per 100,000
residents of that age group and sex, as plotted in Figure 3C. Any pathogen and
age group can be listed; the dashboard draws one panel per pathogen and age
group. The synthetic file holds the Figure 3C points read by eye.

Treatment by day file (`data/treatment-by-day.csv` or `.parquet`): `DAY`
(-1 to 15, days after the positive blood culture), `CATEGORY` (for example
`No antimicrobials`, `Ineffective only`, `Other effective`, `First-line`,
`Multiple effective`, in stacking order from the bottom) and `PATIENTS`, the
number of patients in that category on that day, as in the Figure 6A bars.
The flows between days are not drawn; a table of day-to-day transitions would
be needed for that.

Treatment in the first 72 hours file (`data/treatment-72h.csv` or
`.parquet`): `GROUP` (pathogen group as in Figure 6B, for example
`Klebsiella`, `Fungi`), `OUTCOME` (`Effective first-line`,
`Resistant to first-line`, `Other inappropriate or none`, in that order) and
`PERCENT`. The synthetic files hold the Figure 6A-B values read by eye.

Population file: `DATE`, `CALGARY_POPULATION`, as Statistics Canada mid-year
estimates for the Calgary Health Zone (methods). The synthetic population is
made up to match Figure 1A, so it must be replaced.

## Open questions for the data provider

1. **Patient identifier.** The extract needs a de-identified patient ID. Our
   code calls it `PATIENT_ID`; set `constants.PATIENT_COL` to the real name.
2. **AHS linkage.** Is there a flag for isolates matched with AHS data, or are
   unmatched isolates the ones with empty demographics?
3. **Polymicrobial.** Is `OUTCOME: multiple_organisms` the manuscript's
   polymicrobial definition (two or more bacterial species in one episode)? If
   not, what window defines an episode across species?
4. **Organism names.** `ORGANISM` values must map to the 16 pathogens. In
   particular, how are groups C, D and G streptococci recorded, and which
   *Candida* names are "other *Candida* species"?
5. **Acquisition.** The manuscript uses three classes (community onset,
   healthcare-associated, hospital-acquired, per the 2023 AHS IPC protocol).
   The current extract only has `HOSPITAL_ONSET_72H`; without the three-class
   column the dashboard falls back to two classes.
6. **Prescribing data.** The Treatment tab reads the two summary tables above
   (Figure 6A-B, in-hospital treatment from the day before to 15 days after
   collection, 2011-2022). They need to come from the prescribing extract,
   which is not part of the isolate data. Outpatient DDD for Figure 5 is not
   on the dashboard.

## What the synthetic data does not reproduce

Calibrated to the manuscript: the Figure S1 counts (exact), species totals
(exact), yearly incidence (Figure 1A, read by eye), each species' trend over
time (Figure 2, read), acquisition shares (Figure S3, read), median ages
(Figure 3A, exact), incidence by age and sex (Figure 3C, read; a few points
hidden behind others are left out), and yearly 30-day mortality overall and
for the six species with their own Figure 6C panel (read). Four
*P. aeruginosa* years have no point in Figure 6C; they use its average rate,
so its trend line is flatter than the printed beta (-0.28). Figure 2 is
age-standardized and the dashboard shows crude rates, so the flatter species
curves (*S. aureus*, *E. faecalis*, GBS) follow it less closely.

Not in the manuscript, so not shown: seasonality (month of year). The
pipeline still writes a monthly table, but the dashboard does not display it.

Assumed: sex ratios, age shapes beyond the median, acquisition by species,
mortality of species without a panel in Figure 6C, and all resistance results
(so the synthetic MICs are not calibrated to Figure 4).

## Inconsistencies in the manuscript

Where the text and a figure disagree, the dashboard follows the figure.

- Incidence: the text says 88.2 (2006) to 104.1 (2021) per 100,000; Figure 1A
  shows about 93 to 112.
- Figure 2 (age-standardized) and Figure 1A (crude) differ by about a factor
  of 2: the 16 species in Figure 2 add up to about 244 per 100,000 in 2015,
  Figure 1A shows 123. Age standardization alone seems unlikely to explain
  that much; Figure 2 may count a different unit.
- Mortality: the text says 14.4% overall; the Figure 6C yearly points average
  about 13%.
- Cohort size: the abstract says 28,252 patients and 39,495 isolates, "Added
  value" says 31,952 episodes, and Figure S1 ends at 25,816 isolates from
  23,743 patients.
- Figure 3A n values (for example 10,655 *E. coli*) are larger than Figure S1
  (9,930), so Figure 3 may count before the one-per-year step.
- Figure S1 labels *S. aureus* as "*Streptococcus aureus*".
- *K. pneumoniae* is said to decline "by over 80%" with IRR 0.44 (a 56% decline).
- *C. albicans* IRR 2.16 is given with a 95% CI of 0.71-1.16.
- A truncated sentence ("MDR also declined in S. underscore ...") and a
  placeholder ("Supplementary Table S2 - Need to Add in").
- The abstract mentions "genomic profiles"; the methods describe phenotypic AST.
