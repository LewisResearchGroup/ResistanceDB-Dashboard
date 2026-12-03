"""The APL/AHS outcomes table -> minimum cohort extract, on a small made-up table."""

import pandas as pd

from pipeline import apl_cohort, constants as C
from pipeline.cohort import build_cohort


def outcomes():
    rows = [
        # PID, organism, date, hospital onset, multiple organisms
        ("1", "Escherichia coli", "2010-01-05", "FALSE", "FALSE"),
        ("1", "Escherichia coli", "2010-01-20", "FALSE", "FALSE"),   # same 30-day episode
        ("2", "Staphylococcus aureus", "2011-03-01", "TRUE", "TRUE"),  # polymicrobial
        ("3", "Coagulase negative Staphylococcus", "2012-05-01", "FALSE", "FALSE"),
        ("4", "Group B Streptococcus", "2013-07-01", "TRUE", None),  # no hospital stay recorded
        ("5", "Candida glabrata", "2014-09-01", "FALSE", "FALSE"),
    ]
    df = pd.DataFrame(rows, columns=["APL: PID", "APL: ORG_LONG_NAME", "APL: COLLECT_DTM",
                                     "APL: HOSPITAL_ONSET_72", C.POLYMICROBIAL_COL])
    # Columns the extract must leave out.
    return df.assign(**{"AHS: GENDER": "F", "AHS: NAGE_YR": "50", C.MORTALITY_COL: "FALSE",
                        "BI_NBR": [f"BI_{i}" for i in range(len(df))], "S.SCORE: SOFA": "1"})


def test_keeps_only_the_minimum_columns():
    out = apl_cohort.build(outcomes())
    assert list(out.columns) == apl_cohort.COLUMNS
    assert out[C.LINKED_COL].all()
    assert out.YEAR.tolist() == [2010, 2010, 2011, 2012, 2013, 2014]


def test_runs_through_the_cohort_steps():
    final, flow = build_cohort(apl_cohort.build(outcomes()))
    assert flow["index"] == 5 and flow["monomicrobial"] == 4 and flow["cons"] == 1
    assert sorted(final.PATHOGEN) == ["E. coli", "GBS", "N. glabrata"]
    assert final.set_index("PATHOGEN")[apl_cohort.ONSET_COL].to_dict() == {
        "E. coli": False, "GBS": True, "N. glabrata": False}
