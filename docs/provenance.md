# Provenance of the MICs and zone diameters

How the Resistance tab knows which method produced each result. The
laboratory answered our method questions on 8 December 2026; the rules
below follow those answers. `pipeline/apl_mic.py` (`method`) applies them,
and the "Methods" note at the foot of the dashboard says the same in
short (`web/src/App.tsx`). Keep the three in step.

## Rules

Each result in the APL export is filed under a panel. Its method comes from
the panel's last word, or from the panel itself where it has no code:

| Panel | Method |
| --- | --- |
| ends in `VI` | VITEK 2 |
| `GNB`, `GNB U`, `Entc`, `Entc U`, `BCD GNB`, `BCD STA`, `Sta CF` (no code) | VITEK 2 |
| ends in `MS` | MicroScan |
| ends in `PP` (Pasco panel, MicroScan's precursor; 2006-2009) | MicroScan |
| `GNBnonferm` (no code) | MicroScan |
| ends in `ET` | Etest |
| single-drug panels with no code (`Amox`, `Dapto`, `Vanc`, ...; listed in `SINGLE_DRUG_UNCODED`) | Etest |
| any zone diameter, whatever the panel | Disk diffusion (inferred, see below) |
| an MIC on a disk (`KB`) panel, on no panel, or on a panel no rule covers | Not recorded |

A panel with no code that is in neither list is not guessed: its MICs are
"Not recorded" and `make mic-apl` logs them, so a new panel name in a later
export gets noticed and added to a list.

What the laboratory confirmed:

- All VITEK results are VITEK 2 (not XL or Compact). The cards cover 2006 to
  2022; earlier cards may have been used in very low numbers in the 2000s.
- MicroScan panels were read by eye, with no reader.
- Sensititre was used for yeast only. Yeast panels are not in the genomics
  collection, so they get no rule here.
- For analysis, the laboratory advises applying the 2024 CLSI criteria
  rather than following card changes over time. This is advice, not a
  record of the editions the laboratory applied. The dashboard shows no
  S/I/R, so nothing depends on it yet.

## Counts in the release

Measurements of every isolate in the export (index or not, any genome QC)
on the drugs shown, every repeat counted:

| Method | Measurements |
| --- | ---: |
| VITEK 2 | 404,150 |
| Etest | 2,113 |
| MicroScan | 2,368 |
| Not recorded | 7 |
| Disk diffusion | 16,973 |

Each drug's counts are in `release/tables/methods.csv`. The MIC chart colours each bar by method; its counts (isolates, not
measurements) are in `release/tables/mic_distribution_by_method.csv`.

## Still open

- **Zones on panels with no code** (`Cfaz`, `AC/CZ`, `Pip/Taz`, ...; 13,536
  here): a zone diameter can only come from a disk test, so these are shown
  as disk diffusion. The laboratory's answers name only the `KB` code, so
  this is our inference, and the page says so.
- **MICs on panels mostly used for disks** (`Cfaz`, `Imi`, `Pip/Taz`,
  `Ertapen`, `Cftaz`; about 20): Etest by the single-drug rule, though some
  have VITEK-style values (`<=8`). To ask.
- **`STREPT SP NOT ENT/PNE MICROSTR ET`** (2 MICs): the name says MicroScan,
  the code says Etest; shown as Etest. To ask.
- **Zones on VITEK panels** (220 here, on `GNB`, `GNB U` and `Entc`): disk
  results filed under a VITEK panel. Shown as disk diffusion; not yet
  explained.
- **"Not recorded" MICs** (7): 3 are PathNet Classic (2006) MICs on a
  beta-haemolytic streptococcus disk panel, moved from the zone column to
  the MIC column in the source on 2026-12-09; 4 have no panel.
- What the `CF` and `BCD` codes stand for (the panels are VITEK).
- Whether confirmatory tests (carbapenemase, ESBL, gentamicin synergy)
  changed the reported category. This doesn't affect the MICs shown.
- **Trimethoprim-sulfamethoxazole scale**: VITEK 2 MICs (`<=10` to `>=320`,
  24,618) look like the sum of the two drugs, Etest and MicroScan MICs the
  trimethoprim part; seven VITEK 2 values (5 `<=0.5`, 2 `>2`) look like the
  trimethoprim part. Kept as reported, with a note on the summed rows
  (2026-12-10). To confirm with the laboratory.
