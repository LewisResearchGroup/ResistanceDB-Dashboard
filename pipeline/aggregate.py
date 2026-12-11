"""Turn the row-level cohort into the summary tables the website reads.

The website never sees patient rows: it reads one JSON file of counts. Rows
first go through the manuscript's cohort construction (pipeline/cohort.py).
Run::

    uv run python -m pipeline.aggregate \
        --data data/APL-dashboard-data.parquet \
        --population data/population.parquet \
        --out web/public/data/resistancedb.json

Output tables (each row is a list of integers; categorical values are indices
into the lists in ``meta``):

- ``cube``: [year, organism, onset, sex, age band, isolates, 30-day deaths,
  isolates with known 30-day outcome]
- ``season``: [year, month, organism, isolates]
- ``resistance``: MIC summaries per drug from the separate, organism-free
  MIC table (``--mic``, see pipeline/resistance.py). Nothing here ties a
  resistance result to an organism: drug columns in the cohort extract are
  ignored.

- ``ageStandardized``: [year, organism, age-standardized incidence per
  100,000] read as given from the ``--age-standardized`` table (manuscript
  Figure 2); the browser does not recompute it.

- ``ages``: [organism, sex, age in years (100 = 100 or older), isolates] over
  the whole period, for the age distributions.
- ``ageSexIncidence``: [year, organism, age group, sex, incidence per 100,000]
  read as given from the ``--age-sex-incidence`` table (manuscript Figure 3C);
  age groups index ``meta.ageSexGroups``.

- ``treatment``: from the ``--treatment-by-day`` and ``--treatment-72h`` tables
  (manuscript Figure 6A-B), as given: ``byDay`` rows [day, category,
  patients] and ``first72h`` rows [group, outcome, percent], with the label
  lists alongside.

With ``--export-dir`` the same tables are also written as CSV and Parquet with
readable labels instead of indices, for checking the numbers by hand.
"""

import argparse
import csv
import datetime
import json
import logging
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from . import constants as C
from . import release
from . import drug_ids
from .cohort import build_cohort
from .resistance import (drug_files, read_measurements, read_table as read_mic_table, read_zone_table,
                         summarize as summarize_mic)


def age_band_index(age):
    """Index into ``C.AGE_BANDS`` for each age; a missing age gets ``len(C.AGE_BANDS)`` (Unknown)."""
    bounds = [lo for lo, _ in C.AGE_BANDS]
    return pd.cut(age, bins=bounds + [np.inf], right=False, labels=False).fillna(len(C.AGE_BANDS))


def ages_in_years(df):
    """``NAGE_YR`` as numbers; all missing when the extract has no age column."""
    if "NAGE_YR" not in df.columns:
        return pd.Series(np.nan, index=df.index)
    return pd.to_numeric(df["NAGE_YR"], errors="coerce")


def _ordered_categories(values, preferred):
    present = [v for v in pd.unique(values) if pd.notna(v)]
    return [v for v in preferred if v in present] + sorted(v for v in present if v not in preferred)


def prepare(df, year_min=C.YEARS[0], year_max=C.YEARS[1]):
    """Select the cohort rows and add the coded columns used by ``build``."""
    org_index = {key: i for i, (key, *_rest) in enumerate(C.PATHOGENS)}
    df = df.reset_index(drop=True)
    if C.ACQUISITION_COL in df.columns:
        onset = df[C.ACQUISITION_COL]
    else:  # older extracts only flag hospital onset (collected after 72 h)
        onset = df["HOSPITAL_ONSET_72H"].map({True: C.ACQUISITIONS[2], False: C.ACQUISITIONS[0]})
    # Sex, age, month and mortality are optional: the Overview and Resistance
    # tabs do not need them (docs/data-requirements.md, minimum extract).
    absent = pd.Series(pd.NA, index=df.index, dtype=object)
    out = pd.DataFrame({
        "year": pd.to_numeric(df["YEAR"], errors="coerce"),
        "month": pd.to_numeric(df["MONTH"], errors="coerce") if "MONTH" in df.columns else 0,
        "org": df["PATHOGEN"].map(org_index),
        "onset": onset.fillna("Unknown"),
        "sex": df.get("GENDER", absent).fillna("Unknown"),
        "age": age_band_index(ages_in_years(df)),
    })
    mort = df.get(C.MORTALITY_COL, pd.Series(np.nan, index=df.index))
    # Isolates from the last 30 days of the study have no complete follow-up.
    complete = pd.to_datetime(df["COLLECT_DTM"]) <= pd.Timestamp(C.STUDY_END) - pd.Timedelta(days=C.EPISODE_DAYS)
    known = mort.notna() & complete
    out["known30"] = known.astype(int)
    out["death30"] = (mort.eq(True) & known).astype(int)

    keep = out.year.between(year_min, year_max) & out.org.notna() & out.month.notna()
    dropped = int((~keep).sum())
    if dropped:
        logging.info("dropped %d rows outside the years or organisms, or with a missing month", dropped)
    return out[keep].astype({"year": int, "month": int, "org": int, "age": int}), df[keep]


def read_age_standardized(path):
    """Age-standardized incidence per 100,000: ``YEAR`` plus one column per pathogen.

    Columns may use the pathogen key (``E. coli``) or the full name
    (``Escherichia coli``). Returns a frame indexed by year with key columns.
    """
    df = pd.read_parquet(path) if Path(path).suffix == ".parquet" else pd.read_csv(path)
    if "YEAR" not in df.columns:
        raise ValueError(f"{path} needs a YEAR column")
    names = {name: key for key, name, *_rest in C.PATHOGENS}
    keys = {key for key, *_rest in C.PATHOGENS}
    rename = {c: names.get(c, c) for c in df.columns if c != "YEAR"}
    unknown = [c for c, k in rename.items() if k not in keys]
    if unknown:
        raise ValueError(f"{path} has columns that are not study pathogens: {unknown}")
    return df.rename(columns=rename).set_index("YEAR").astype(float)


def age_standardized_rows(table, year_min, year_max):
    org_index = {key: i for i, (key, *_rest) in enumerate(C.PATHOGENS)}
    rows = []
    for year, rates in table.iterrows():
        if year_min <= year <= year_max:
            rows += [[int(year), org_index[k], round(float(v), 3)] for k, v in rates.items() if pd.notna(v)]
    return rows


def read_age_sex_incidence(path):
    """Incidence by age group and sex: YEAR, ORGANISM, AGE_GROUP, SEX, RATE (long format)."""
    df = pd.read_parquet(path) if Path(path).suffix == ".parquet" else pd.read_csv(path)
    missing = [c for c in ["YEAR", "ORGANISM", "AGE_GROUP", "SEX", "RATE"] if c not in df.columns]
    if missing:
        raise ValueError(f"{path} needs columns {missing}")
    names = {name: key for key, name, *_rest in C.PATHOGENS}
    keys = {key for key, *_rest in C.PATHOGENS}
    df = df.assign(ORGANISM=df.ORGANISM.map(lambda o: names.get(o, o)), AGE_GROUP=df.AGE_GROUP.astype(str))
    unknown = sorted(set(df.ORGANISM) - keys)
    if unknown:
        raise ValueError(f"{path} has organisms that are not study pathogens: {unknown}")
    return df


def age_sex_rows(table, sexes, year_min, year_max):
    """Rows for the summary and the list of age groups, in first-seen order."""
    org_index = {key: i for i, (key, *_rest) in enumerate(C.PATHOGENS)}
    groups = list(dict.fromkeys(table.AGE_GROUP))
    rows = []
    for r in table.itertuples(index=False):
        if year_min <= r.YEAR <= year_max and r.SEX in sexes and pd.notna(r.RATE):
            rows.append([int(r.YEAR), org_index[r.ORGANISM], groups.index(r.AGE_GROUP),
                         sexes.index(r.SEX), round(float(r.RATE), 3)])
    return rows, groups


def _read_table(path, columns):
    df = pd.read_parquet(path) if Path(path).suffix == ".parquet" else pd.read_csv(path)
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{path} needs columns {missing}")
    return df


def read_treatment(by_day_path=None, h72_path=None):
    """Treatment tables (manuscript Figure 6A-B) as JSON-ready lists; None where a file is absent."""
    out = {}
    if by_day_path is not None:
        df = _read_table(by_day_path, ["DAY", "CATEGORY", "PATIENTS"])
        cats = list(dict.fromkeys(df.CATEGORY.astype(str)))
        out["categories"] = cats
        out["byDay"] = [[int(r.DAY), cats.index(str(r.CATEGORY)), int(r.PATIENTS)] for r in df.itertuples(index=False)]
    if h72_path is not None:
        df = _read_table(h72_path, ["GROUP", "OUTCOME", "PERCENT"])
        groups = list(dict.fromkeys(df.GROUP.astype(str)))
        outcomes = list(dict.fromkeys(df.OUTCOME.astype(str)))
        out["groups"] = groups
        out["outcomes"] = outcomes
        out["first72h"] = [[groups.index(str(r.GROUP)), outcomes.index(str(r.OUTCOME)), round(float(r.PERCENT), 2)]
                           for r in df.itertuples(index=False)]
    return out or None


def build(df, population=None, year_min=C.YEARS[0], year_max=C.YEARS[1], age_standardized=None,
          age_sex_incidence=None, treatment=None, mic=None, zones=None, measurements=None):
    """Build the JSON-serialisable summary for the website."""
    cohort, flow = build_cohort(df)
    coded, raw = prepare(cohort, year_min, year_max)
    onsets = _ordered_categories(coded.onset, C.ACQUISITIONS + ["Unknown"])
    sexes = _ordered_categories(coded.sex, ["Female", "Male", "Unknown"])
    coded = coded.assign(
        onset=coded.onset.map({v: i for i, v in enumerate(onsets)}),
        sex=coded.sex.map({v: i for i, v in enumerate(sexes)}),
    )

    cube = (
        coded.groupby(["year", "org", "onset", "sex", "age"])
        .agg(n=("org", "size"), d30=("death30", "sum"), k30=("known30", "sum"))
        .reset_index()
    )
    season = (coded.groupby(["year", "month", "org"]).size().rename("n").reset_index()
              if "MONTH" in raw.columns else pd.DataFrame(columns=["year", "month", "org", "n"]))
    age_years = ages_in_years(raw).clip(upper=100).to_numpy()
    known_age = ~np.isnan(age_years)
    ages = (coded[known_age].assign(years=age_years[known_age].astype(int))
            .groupby(["org", "sex", "years"]).size().rename("n").reset_index())
    age_bands = [label for _lo, label in C.AGE_BANDS]
    if (coded.age == len(C.AGE_BANDS)).any():
        age_bands.append("Unknown")
    agesex, agesex_groups = (age_sex_rows(age_sex_incidence, sexes, year_min, year_max)
                             if age_sex_incidence is not None else ([], []))

    ignored = [d for d in C.DRUGS if d in raw.columns]
    if ignored:
        logging.warning("ignoring %d drug columns in the cohort extract: resistance comes only from the "
                        "organism-free MIC table", len(ignored))

    years = list(range(year_min, year_max + 1))
    # The population is optional while the dashboard shows no rates per 100,000.
    pop_by_year = pd.Series(dtype=float)
    if population is not None:
        pop = population.copy()
        pop["year"] = pd.to_datetime(pop["DATE"]).dt.year
        pop_by_year = pop.groupby("year").CALGARY_POPULATION.mean()
        missing = [y for y in years if y not in pop_by_year.index]
        if missing:
            raise ValueError(f"population data has no values for years {missing}")

    synthetic = "SYNTHETIC" in df.columns and bool(df["SYNTHETIC"].fillna(False).all())

    return {
        "meta": {
            "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "synthetic": synthetic,
            "years": [year_min, year_max],
            "organisms": [
                {"name": name, "short": short, "group": group, "italic": italic}
                for _key, name, short, group, italic in C.PATHOGENS
            ],
            "ageSexGroups": agesex_groups,
            # Counts after each cohort step (Supplementary Figure S1).
            "cohort": flow,
            "groups": C.GROUPS,
            "onsets": onsets,
            "sexes": sexes,
            "ageBands": age_bands,
        },
        "population": {str(y): round(float(pop_by_year[y])) for y in years if y in pop_by_year.index},
        "cube": cube[["year", "org", "onset", "sex", "age", "n", "d30", "k30"]].astype(int).values.tolist(),
        "season": season[["year", "month", "org", "n"]].astype(int).values.tolist(),
        "resistance": summarize_mic(mic, zones, measurements) if mic is not None else None,
        "treatment": treatment,
        "ages": ages[["org", "sex", "years", "n"]].astype(int).values.tolist(),
        "ageSexIncidence": agesex,
        "ageStandardized": (
            age_standardized_rows(age_standardized, year_min, year_max) if age_standardized is not None else []),
    }


def export_tables(summary):
    """The summary tables as labelled DataFrames, for checking by hand."""
    m = summary["meta"]
    org = [o["name"] for o in m["organisms"]]
    lab = {
        "organism": org, "onset": m["onsets"], "sex": m["sexes"],
        "age_band": m["ageBands"],
    }

    def frame(rows, cols):
        df = pd.DataFrame(rows, columns=cols)
        for col, names in lab.items():
            if col in df:
                df[col] = df[col].map(dict(enumerate(names)))
        return df

    keys = ["year", "organism", "onset", "sex", "age_band"]
    cube = frame(summary["cube"], keys + ["isolates", "deaths_30d", "known_outcome_30d"])
    res = summary.get("resistance") or {"drugs": []}
    mic_summary = pd.DataFrame(
        [[d["name"], d["tested"], d["dist"][0][0], d["dist"][-1][0]] for d in res["drugs"]],
        columns=["drug", "tested", "lowest_mic", "highest_mic"])
    mic_dist = pd.DataFrame([(d["name"], label, n) for d in res["drugs"] for label, n in d["dist"]],
                            columns=["drug", "mic", "isolates"])
    pop = pd.DataFrame(sorted(summary["population"].items()), columns=["year", "population"])
    pop["year"] = pop.year.astype(int)
    flow = pd.DataFrame(list(m["cohort"].items()), columns=["step", "count"])
    tr = summary.get("treatment") or {}
    by_day = pd.DataFrame(tr.get("byDay", []), columns=["day", "category", "patients"])
    by_day["category"] = by_day.category.map(dict(enumerate(tr.get("categories", []))))
    h72 = pd.DataFrame(tr.get("first72h", []), columns=["group", "outcome", "percent"])
    h72["group"] = h72.group.map(dict(enumerate(tr.get("groups", []))))
    h72["outcome"] = h72.outcome.map(dict(enumerate(tr.get("outcomes", []))))
    age_std = frame(summary.get("ageStandardized", []), ["year", "organism", "rate_per_100k"])
    ages = frame(summary.get("ages", []), ["organism", "sex", "age_years", "isolates"])
    agesex = frame(summary.get("ageSexIncidence", []), ["year", "organism", "age_group", "sex", "rate_per_100k"])
    agesex["age_group"] = agesex.age_group.map(dict(enumerate(m.get("ageSexGroups", []))))
    return {
        "cohort_flow": flow,
        "treatment_by_day": by_day,
        "treatment_72h": h72,
        "population": pop,
        "cube": cube,
        "season": frame(summary["season"], ["year", "month", "organism", "isolates"]),
        "mic_summary": mic_summary,
        "mic_distribution": mic_dist,
        "age_standardized_incidence": age_std,
        "ages": ages,
        "age_sex_incidence": agesex,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=Path("data/APL-dashboard-data.parquet"))
    parser.add_argument("--population", type=Path, default=Path("data/population.parquet"))
    parser.add_argument("--out", type=Path, default=Path("web/public/data/resistancedb.json"))
    parser.add_argument("--age-standardized", type=Path, default=Path("data/age-standardized-incidence.csv"),
                        help="age-standardized incidence per organism (manuscript Figure 2)")
    parser.add_argument("--age-sex-incidence", type=Path, default=Path("data/age-sex-incidence.csv"),
                        help="incidence by age group and sex (manuscript Figure 3C)")
    parser.add_argument("--treatment-by-day", type=Path, default=Path("data/treatment-by-day.csv"),
                        help="patients by treatment category and day (manuscript Figure 6A)")
    parser.add_argument("--treatment-72h", type=Path, default=Path("data/treatment-72h.csv"),
                        help="treatment in the first 72 hours by pathogen group (manuscript Figure 6B)")
    parser.add_argument("--mic", type=Path, default=Path("data/mic-isolates.csv"),
                        help="organism-free MIC table, one row per isolate (pipeline/resistance.py)")
    parser.add_argument("--zones", type=Path, default=Path("data/zone-isolates.csv"),
                        help="Kirby-Bauer zone diameters, one row per isolate (pipeline/resistance.py)")
    parser.add_argument("--measurements", type=Path, default=Path("data/mic-measurements.csv"),
                        help="every MIC and zone measurement, repeats kept, for the downloads "
                             "(pipeline/resistance.py); without it each isolate's single values are used. "
                             "Required with --release")
    parser.add_argument("--drug-ids", type=Path, default=None,
                        help="the private crosswalk holding each isolate's ID per drug (pipeline/drug_ids.py), "
                             "used in the downloads instead of isolate_id; new pairs' IDs are added to it. "
                             "Required with --release")
    parser.add_argument("--year-min", type=int, default=C.YEARS[0])
    parser.add_argument("--year-max", type=int, default=C.YEARS[1])
    parser.add_argument("--export-dir", type=Path, default=None,
                        help="also write each table as CSV and Parquet here")
    parser.add_argument("--release", action="store_true",
                        help="keep only what is published (pipeline/release.py), and write the "
                             "released tables as CSV in tables/ next to --out for review")
    args = parser.parse_args(argv)
    if args.release and args.mic.exists() and not args.measurements.exists():
        # without it the downloads would hold one value per isolate, every repeat lost
        parser.error(f"--release needs the measurement table, and {args.measurements} is missing")
    if args.release and args.mic.exists() and (args.drug_ids is None or not args.drug_ids.exists()):
        # without it the downloads would hold isolate_id, which joins every drug's file
        parser.error("--release needs --drug-ids, the crosswalk of each isolate's ID per drug")
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    age_std = None
    if args.age_standardized.exists():
        age_std = read_age_standardized(args.age_standardized)
    else:
        logging.info("%s not found; the Organisms tab cards will show crude incidence", args.age_standardized)
    agesex = None
    if args.age_sex_incidence.exists():
        agesex = read_age_sex_incidence(args.age_sex_incidence)
    else:
        logging.info("%s not found; the age and sex incidence panels are left out", args.age_sex_incidence)
    treatment = read_treatment(
        args.treatment_by_day if args.treatment_by_day.exists() else None,
        args.treatment_72h if args.treatment_72h.exists() else None,
    )
    if treatment is None:
        logging.info("no treatment tables found; the Treatment tab will be empty")
    mic = None
    if args.mic.exists():
        mic = read_mic_table(args.mic)
    else:
        logging.warning("%s not found; the Resistance tab will be empty", args.mic)
    zones = read_zone_table(args.zones) if args.zones.exists() else None
    if zones is None:
        logging.info("%s not found; no zone diameters", args.zones)
    measurements = read_measurements(args.measurements) if mic is not None and args.measurements.exists() else None
    if mic is not None and measurements is None:
        logging.info("%s not found; the downloads hold one MIC and zone per isolate, with no method", args.measurements)
    summary = build(
        pd.read_parquet(args.data), pd.read_parquet(args.population) if args.population.exists() else None,
        year_min=args.year_min, year_max=args.year_max, age_standardized=age_std,
        age_sex_incidence=agesex, treatment=treatment, mic=mic, zones=zones, measurements=measurements,
    )
    if args.release:
        summary = release.release(summary)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, separators=(",", ":")))
    logging.info(
        "wrote %s (%s data; %d cube rows, %.0f KB)",
        args.out, "synthetic" if summary["meta"]["synthetic"] else "real",
        len(summary["cube"]), args.out.stat().st_size / 1024,
    )
    # Each drug's download, one file per drug, with the isolate's ID for that drug only.
    if mic is not None:
        resistance_files = args.out.parent / "mic"
        if args.release:  # no file left over from an earlier release
            shutil.rmtree(resistance_files, ignore_errors=True)
        ids = drug_ids.assign(args.drug_ids, measurements) if args.drug_ids else None
        drug_files(mic, resistance_files, zones, measurements, ids)
        logging.info("wrote one download per drug to %s (one row per measurement)", resistance_files)
    if args.release:
        review = args.out.parent / "tables"
        shutil.rmtree(review, ignore_errors=True)
        review.mkdir()
        for name, rows in release.tables(summary).items():
            with open(review / f"{name}.csv", "w", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(rows)
        logging.info("wrote the released tables, readable, to %s", review)
    if args.export_dir:
        args.export_dir.mkdir(parents=True, exist_ok=True)
        for name, df in export_tables(summary).items():
            df.to_csv(args.export_dir / f"{name}.csv", index=False)
            df.to_parquet(args.export_dir / f"{name}.parquet", index=False)
        logging.info("wrote CSV and Parquet tables to %s", args.export_dir)


if __name__ == "__main__":
    main()
