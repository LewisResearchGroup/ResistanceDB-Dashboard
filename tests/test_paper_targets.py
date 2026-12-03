"""The synthetic data, after the manuscript's processing, reproduces its figures.

This is the check that the generator (pipeline/mock_data.py) and the cohort
construction (pipeline/cohort.py) agree with the manuscript. Once the real data
is available, the same assertions against it show whether the processing
matches what the authors did.
"""

import pandas as pd
import pytest

from pipeline import aggregate, constants as C, paper_targets as T
from pipeline.cohort import build_cohort
from pipeline.mock_data import (make_age_sex_incidence, make_age_standardized, make_cohort, make_population,
                                make_treatment_72h, make_treatment_by_day)


@pytest.fixture(scope="module")
def raw():
    return make_cohort(seed=7)


@pytest.fixture(scope="module")
def cohort(raw):
    return build_cohort(raw)


@pytest.fixture(scope="module")
def summary(raw):
    return aggregate.build(raw, make_population())


def test_cohort_flow_matches_figure_s1(cohort):
    _df, flow = cohort
    F = T.FLOW
    assert flow["raw"] == F["raw"]
    assert flow["raw"] - flow["linked"] == F["unlinked"]
    assert flow["linked"] - flow["index"] == F["non_index"]
    assert flow["index"] - flow["monomicrobial"] == F["polymicrobial"]
    assert flow["cons"] == F["cons"] and flow["unknown_species"] == F["unknown_species"]
    assert flow["pathogens"] - flow["final"] == F["repeat_in_year"]
    assert flow["final"] == F["final"]
    assert flow["patients"] == T.PATIENTS


def test_species_counts_match_figure_s1(cohort):
    df, _flow = cohort
    assert df.PATHOGEN.value_counts().to_dict() == T.SPECIES_COUNTS


def test_incidence_matches_figure_1a(summary):
    counts = pd.DataFrame(summary["cube"]).groupby(0)[5].sum()
    for y in T.YEARS:
        inc = counts[y] / summary["population"][str(y)] * 1e5
        assert inc == pytest.approx(T.INCIDENCE[y], abs=0.5), y


def test_acquisition_shares_match_figure_s3(summary):
    onsets = summary["meta"]["onsets"]
    cube = pd.DataFrame(summary["cube"])
    ha, hca = onsets.index("Hospital-acquired"), onsets.index("Healthcare-associated")
    for y, g in cube.groupby(0):
        total = g[5].sum()
        assert g[g[2] == ha][5].sum() / total == pytest.approx(T.HOSPITAL_ACQUIRED[y], abs=0.01), y
        both = g[g[2].isin([ha, hca])][5].sum() / total
        assert both == pytest.approx(T.HOSPITAL_OR_HEALTHCARE[y], abs=0.01), y


def test_median_ages_match_figure_3(cohort):
    df, _flow = cohort
    for p, median in T.MEDIAN_AGE.items():
        assert df[df.PATHOGEN == p].NAGE_YR.median() == pytest.approx(median, abs=1.5), p


def test_mortality_matches_figure_6c(summary):
    cube = pd.DataFrame(summary["cube"]).groupby(0)[[6, 7]].sum()
    for y in T.YEARS:
        assert 100 * cube.loc[y, 6] / cube.loc[y, 7] == pytest.approx(T.MORTALITY[y], abs=0.3), y


def test_last_30_days_have_no_known_outcome(cohort):
    df, _flow = cohort
    late = df.COLLECT_DTM > pd.Timestamp(C.STUDY_END) - pd.Timedelta(days=30)
    assert late.any() and df.loc[late, C.MORTALITY_COL].isna().all()


def test_species_trends_follow_figure_2(summary):
    """Each species' yearly incidence has the shape of its Figure 2 curve.

    Figure 2 is age-standardized while these are crude rates that must also add
    up to Figure 1A, whose 2010-2015 rise is steeper than the flatter species
    curves; those (S. aureus, E. faecalis, GBS) correlate at about 0.77.
    """
    import numpy as np
    keys = [p[0] for p in C.PATHOGENS]
    cube = pd.DataFrame(summary["cube"]).groupby([1, 0])[5].sum()
    for p, trend in T.SPECIES_TREND.items():
        inc = [cube.get((keys.index(p), y), 0) / summary["population"][str(y)] * 1e5 for y in T.YEARS]
        assert np.corrcoef(inc, trend)[0, 1] > 0.75, p


def test_age_standardized_table_is_figure_2(tmp_path):
    """The organism cards show Figure 2's values exactly as given in the table."""
    fn = tmp_path / "std.csv"
    make_age_standardized().to_csv(fn, index=False)
    table = aggregate.read_age_standardized(fn)
    rows = aggregate.age_standardized_rows(table, T.YEARS[0], T.YEARS[-1])
    keys = [p[0] for p in C.PATHOGENS]
    for year, org, rate in rows:
        assert rate == pytest.approx(T.SPECIES_TREND[keys[org]][year - T.YEARS[0]])
    assert len(rows) == len(T.YEARS) * len(keys)


def test_age_sex_table_is_figure_3c(tmp_path):
    fn = tmp_path / "agesex.csv"
    make_age_sex_incidence().to_csv(fn, index=False)
    rows, groups = aggregate.age_sex_rows(aggregate.read_age_sex_incidence(fn), ["Female", "Male"], 2006, 2022)
    keys = [p[0] for p in C.PATHOGENS]
    expected = sum(r is not None for by_sex in T.AGE_SEX_INCIDENCE.values() for rs in by_sex.values() for r in rs)
    assert len(rows) == expected
    for year, org, g, sex, rate in rows:
        target = T.AGE_SEX_INCIDENCE[(keys[org], groups[g])][["Female", "Male"][sex]][year - 2006]
        assert rate == pytest.approx(target)


def test_age_table_counts_every_cohort_row(cohort, summary):
    df, _flow = cohort
    assert sum(r[3] for r in summary["ages"]) == len(df)


def test_species_mortality_matches_figure_6c(summary):
    """Each of the six Figure 6C species follows its yearly points (to one death)."""
    keys = [p[0] for p in C.PATHOGENS]
    cube = pd.DataFrame(summary["cube"]).groupby([1, 0])[[6, 7]].sum()
    for p, rates in T.SPECIES_MORTALITY_TREND.items():
        for y, rate in zip(T.YEARS, rates):
            if rate is None:
                continue
            deaths, known = cube.loc[(keys.index(p), y)]
            assert 100 * deaths / known == pytest.approx(rate, abs=100 / known), (p, y)


def test_treatment_tables_are_figure_6ab(tmp_path):
    day_fn, h72_fn = tmp_path / "day.csv", tmp_path / "h72.csv"
    make_treatment_by_day().to_csv(day_fn, index=False)
    make_treatment_72h().to_csv(h72_fn, index=False)
    t = aggregate.read_treatment(day_fn, h72_fn)
    assert t["categories"] == T.TREATMENT_CATEGORIES
    for day, cat, n in t["byDay"]:
        assert n == T.TREATMENT_BY_DAY[day][cat]
    assert t["outcomes"] == T.TREATMENT_72H_OUTCOMES
    for g, o, pct in t["first72h"]:
        assert pct == pytest.approx(T.TREATMENT_72H[t["groups"][g]][o])
    # Each pathogen group's shares add up to 100%.
    for values in T.TREATMENT_72H.values():
        assert sum(values) == pytest.approx(100, abs=0.2)
