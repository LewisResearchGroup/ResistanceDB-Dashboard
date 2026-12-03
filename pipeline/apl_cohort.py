"""Build the minimum cohort extract for the Overview from the APL/AHS outcomes table.

Reads the outcomes and severity-scores table (one row per isolate, linked with
AHS records) and writes only the columns the Overview needs
(``constants.MINIMAL_COLUMNS``, with ``HOSPITAL_ONSET_72H`` standing in for
the three-class acquisition). Ages, sex, outcomes, comorbidities and severity
scores are not written. Run::

    uv run python -m pipeline.apl_cohort \\
        --outcomes /path/to/231107-AW__Outcomes_and_SeverityScores.csv \\
        --out data/apl-cohort.parquet

Mapping:

- ``COLLECT_DTM`` and ``YEAR`` from ``APL: COLLECT_DTM``;
- ``ORGANISM`` from ``APL: ORG_LONG_NAME``;
- ``PATIENT_ID`` from ``APL: PID`` (de-identified);
- ``AHS_MATCHED``: true for every row, since the table only holds isolates
  linked with AHS records;
- ``OUTCOME: multiple_organisms`` as given (empty where the isolate has no
  hospital stay; the cohort counts those as monomicrobial);
- ``HOSPITAL_ONSET_72H`` from ``APL: HOSPITAL_ONSET_72``. The table has no
  healthcare-associated class, so the Overview shows two classes: community
  onset (collected within 72 hours of admission, or outside hospital) and
  hospital-acquired.

The cohort steps themselves (30-day index isolates, monomicrobial, the 16
pathogens, one per patient, pathogen and year) run in pipeline/cohort.py, as
for any extract.
"""

import argparse
import logging
from pathlib import Path

import pandas as pd

from . import constants as C

ONSET_COL = "HOSPITAL_ONSET_72H"
COLUMNS = ["COLLECT_DTM", "YEAR", "ORGANISM", C.PATIENT_COL, C.LINKED_COL, C.POLYMICROBIAL_COL, ONSET_COL]


def _flag(col):
    """TRUE/FALSE text to a nullable boolean; anything else is missing."""
    text = col.astype("string").str.strip().str.lower()
    return text.map({"true": True, "1": True, "false": False, "0": False}).astype("boolean")


def build(outcomes):
    """The minimum cohort extract from the outcomes table."""
    dtm = pd.to_datetime(outcomes["APL: COLLECT_DTM"], errors="coerce")
    out = pd.DataFrame({
        "COLLECT_DTM": dtm,
        "YEAR": dtm.dt.year.astype("Int64"),
        "ORGANISM": outcomes["APL: ORG_LONG_NAME"].astype("string").str.strip(),
        C.PATIENT_COL: outcomes["APL: PID"].astype("string"),
        C.LINKED_COL: True,
        C.POLYMICROBIAL_COL: _flag(outcomes[C.POLYMICROBIAL_COL]),
        ONSET_COL: _flag(outcomes["APL: HOSPITAL_ONSET_72"]),
    })
    bad = out.COLLECT_DTM.isna() | out[C.PATIENT_COL].isna() | out[ONSET_COL].isna()
    if bad.any():
        logging.info("dropped %d rows without a collection date, patient or onset flag", int(bad.sum()))
    out = out[~bad].reset_index(drop=True)
    unmapped = out.ORGANISM[~out.ORGANISM.isin(C.PATHOGEN_OF_ORGANISM)].value_counts(dropna=False)
    logging.info("rows: %d; not one of the 16 pathogens (dropped by the cohort steps): %d, %s",
                 len(out), int(unmapped.sum()), unmapped.head(6).to_dict())
    return out[COLUMNS]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--outcomes", type=Path, required=True, help="outcomes and severity scores CSV")
    parser.add_argument("--out", type=Path, default=Path("data/apl-cohort.parquet"))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    table = build(pd.read_csv(args.outcomes, dtype=str))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(args.out, index=False)
    logging.info("wrote %s (%d rows, columns %s)", args.out, len(table), list(table.columns))


if __name__ == "__main__":
    main()
