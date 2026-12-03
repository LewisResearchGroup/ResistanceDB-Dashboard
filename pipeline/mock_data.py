"""Generate a synthetic CBSIC dataset calibrated to the manuscript figures.

Nothing here is derived from patient records. The rows are random, but they
are built so that the manuscript's processing (pipeline/cohort.py) reproduces
the published cohort: the Supplementary Figure S1 counts at every step, the
species totals, the Figure 1A incidence trend, the Figure S3 acquisition
shares, the Figure 3 median ages and the Figure 6C mortality. The targets are
in pipeline/paper_targets.py. Replace the files with the real parquet files to
use real data::

    uv run python -m pipeline.mock_data --out-dir data

Assumptions not taken from the manuscript (sex ratios, age shapes,
resistance rates) are marked where they are set.
"""

import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from . import constants as C
from . import paper_targets as T
from . import resistance
from .cohort import build_cohort

# Not used for now; kept in case it comes back.
# PATHOGEN_KEYS = [p[0] for p in C.PATHOGENS]
PATHOGEN_NAME = {p[0]: p[1] for p in C.PATHOGENS}

# ORGANISM values emitted per pathogen (the generator picks one).
ORGANISM_NAMES = {
    "GAS": ["Streptococcus pyogenes"], "GBS": ["Streptococcus agalactiae"],
    "GCS": ["Group C Streptococcus"], "GDS": ["Group D Streptococcus"], "GGS": ["Group G Streptococcus"],
    "Other Candida": ["Candida parapsilosis", "Candida tropicalis", "Candida lusitaniae",
                      "Candida krusei", "Candida guilliermondii"],
}
CONS_NAMES = ["Staphylococcus epidermidis", "Staphylococcus hominis", "Staphylococcus capitis"]
UNKNOWN_NAME = "Unidentified organism"

# The older 11-group ORG_GROUP column, kept so the file keeps the source schema.
LEGACY_GROUP = {
    "GAS": "Beta-hemolytic Streptococcus", "GBS": "Beta-hemolytic Streptococcus",
    "GCS": "Beta-hemolytic Streptococcus", "GDS": "Beta-hemolytic Streptococcus",
    "GGS": "Beta-hemolytic Streptococcus", "C. albicans": "Candida species",
    "N. glabrata": "Candida species", "Other Candida": "Candida species",
}

# Assumed: share of male patients (the text notes E. coli skews female and
# S. aureus, K. pneumoniae and E. faecalis skew male in older adults).
MALE_SHARE = {"E. coli": 0.42, "GBS": 0.45, "S. aureus": 0.63, "K. pneumoniae": 0.58,
              "E. faecalis": 0.66, "P. aeruginosa": 0.62}
# Assumed: share of infants (age 0-1), matching the early peaks in Figure 3A.
INFANT_SHARE = {"GBS": 0.20, "GAS": 0.08, "S. pneumoniae": 0.08, "GDS": 0.08, "K. oxytoca": 0.07,
                "Other Candida": 0.08, "E. faecalis": 0.05, "C. albicans": 0.05, "E. coli": 0.04}
# Assumed: relative chance of hospital acquisition (the text notes C. albicans
# is mostly hospital-acquired).
HOSPITAL_WEIGHT = {"C. albicans": 3.0, "N. glabrata": 3.0, "Other Candida": 3.0, "E. faecium": 2.5,
                   "E. faecalis": 1.5, "P. aeruginosa": 1.5, "K. pneumoniae": 1.3, "E. coli": 0.7,
                   "GAS": 0.4, "S. pneumoniae": 0.4, "GBS": 0.6}

GRAM_NEG_PANEL = {
    "Ampicillin": 0.50, "Amoxicillin-clavulanate": 0.20, "Cefazolin": 0.25,
    "Ceftriaxone": 0.10, "Ceftazidime": 0.09, "Cefepime": 0.06,
    "Piperacillin-tazobactam": 0.06, "Meropenem": 0.01, "Ertapenem": 0.01,
    "Gentamicin": 0.08, "Tobramycin": 0.08, "Amikacin": 0.01,
    "Ciprofloxacin": 0.20, "Trimethoprim-sulfamethoxazole": 0.25,
    "Nitrofurantoin": 0.05, "Tigecycline": 0.02,
}
PSEUDOMONAS_PANEL = {
    "Ceftazidime": 0.10, "Cefepime": 0.10, "Piperacillin-tazobactam": 0.12,
    "Meropenem": 0.08, "Gentamicin": 0.08, "Tobramycin": 0.05,
    "Amikacin": 0.03, "Ciprofloxacin": 0.15, "Ceftolozane-tazobactam": 0.03,
    "Colistin": 0.01,
}
STAPH_PANEL = {
    "Penicillin": 0.80, "Cloxacillin": 0.15, "Cefazolin": 0.15,
    "Erythromycin": 0.30, "Clindamycin": 0.20, "Vancomycin": 0.00,
    "Daptomycin": 0.01, "Linezolid": 0.00, "Trimethoprim-sulfamethoxazole": 0.05,
    "Tetracycline": 0.08, "Rifampin": 0.02, "Fusidic Acid": 0.08,
    "Mupirocin": 0.04, "Ciprofloxacin": 0.25,
}
STREP_PANEL = {
    "Penicillin": 0.05, "Ampicillin": 0.03, "Ceftriaxone": 0.02,
    "Erythromycin": 0.20, "Clindamycin": 0.15, "Vancomycin": 0.00,
    "Levofloxacin": 0.02, "Tetracycline": 0.20, "Chloramphenicol": 0.03,
}
ENTERO_PANEL = {
    "Ampicillin": 0.05, "Penicillin": 0.10, "Vancomycin": 0.03,
    "Linezolid": 0.01, "Daptomycin": 0.01, "Gentamicin": 0.30,
    "Streptomycin": 0.30, "Tigecycline": 0.01, "Tetracycline": 0.60,
}
CANDIDA_PANEL = {
    "Fluconazole": 0.10, "Voriconazole": 0.04, "Itraconazole": 0.06,
    "Posaconazole": 0.04, "Caspofungin": 0.02, "Micafungin": 0.02,
    "Anidulafungin": 0.02, "Amphotericin B": 0.01, "5-Fluorocytosine": 0.02,
}
# Assumed resistance rates; not calibrated to the manuscript.
PANELS = {
    "E. coli": GRAM_NEG_PANEL,
    "K. pneumoniae": {**GRAM_NEG_PANEL, "Ampicillin": 0.98},
    "K. oxytoca": {**GRAM_NEG_PANEL, "Ampicillin": 0.98},
    "P. aeruginosa": PSEUDOMONAS_PANEL,
    "S. aureus": STAPH_PANEL,
    "CoNS": {**STAPH_PANEL, "Cloxacillin": 0.60, "Cefazolin": 0.60},
    "S. pneumoniae": {**STREP_PANEL, "Penicillin": 0.10, "Moxifloxacin": 0.01, "Meropenem": 0.02},
    "GAS": STREP_PANEL, "GBS": STREP_PANEL, "GCS": STREP_PANEL, "GDS": STREP_PANEL, "GGS": STREP_PANEL,
    "E. faecalis": ENTERO_PANEL,
    "E. faecium": {**ENTERO_PANEL, "Ampicillin": 0.85, "Penicillin": 0.90, "Vancomycin": 0.15},
    "C. albicans": CANDIDA_PANEL, "N. glabrata": {**CANDIDA_PANEL, "Fluconazole": 0.25},
    "Other Candida": CANDIDA_PANEL,
}

FACILITY_WEIGHTS = {"FMC": 0.35, "PLC": 0.25, "RGH": 0.15, "SHC": 0.10, "ACH": 0.08, "Other": 0.07}
ENCR_GROUPS = ["Emergency", "Inpatient", "Outpatient", "ICU"]

DEATH_COLS = [("SevenDay_Death", 7), ("ThirtyDay_Death", 30), ("SixWeek_Death", 42),
              ("ThreeMo_Death", 91), ("SixMo_Death", 182), ("NineMo_Death", 273), ("OneYear_Death", 365)]
STUDY_END = pd.Timestamp(C.STUDY_END)


def _split(total, weights):
    """Integers proportional to ``weights`` that sum exactly to ``total``."""
    w = np.asarray(weights, dtype=float)
    raw = total * w / w.sum()
    out = np.floor(raw).astype(int)
    out[np.argsort(raw - out)[::-1][: total - out.sum()]] += 1
    return out


def yearly_counts():
    """Final-cohort infections per year and pathogen, and the population.

    Starts from each species' Figure 2 curve and rescales it (iterative
    proportional fitting) so that species totals match Figure S1 exactly and
    yearly totals follow Figure 1A incidence times a population growing from
    1.0 to 1.7 million. The population is then set so that incidence matches
    Figure 1A exactly.
    """
    years = T.YEARS
    lo, hi = T.POPULATION_RANGE
    pop0 = np.linspace(lo, hi, len(years))
    species = list(T.SPECIES_COUNTS)
    w = np.array([T.INCIDENCE[y] for y in years]) * pop0
    row_target = w / w.sum() * T.FLOW["final"]
    col_target = np.array([T.SPECIES_COUNTS[p] for p in species], dtype=float)
    # Figure 2 is per 100,000; times the population gives the expected counts' shape.
    m = np.array([T.SPECIES_TREND[p] for p in species], dtype=float).T * pop0[:, None]
    for _ in range(200):
        m *= (row_target / m.sum(axis=1))[:, None]
        m *= col_target / m.sum(axis=0)
    counts = pd.DataFrame({p: _split(T.SPECIES_COUNTS[p], m[:, j]) for j, p in enumerate(species)}, index=years)
    population = {y: counts.loc[y].sum() / T.INCIDENCE[y] * 1e5 for y in years}
    return counts, population


def _dates(rng, years, latest=None):
    """Random collection times in the given years, with a mild late-summer peak."""
    n = len(years)
    month_w = 1 + 0.15 * np.cos((np.arange(1, 13) - 8) / 12 * 2 * np.pi)
    month = rng.choice(np.arange(1, 13), size=n, p=month_w / month_w.sum())
    day = rng.integers(1, 29, size=n)
    t = pd.to_datetime(pd.DataFrame({"year": years, "month": month, "day": day})) \
        + pd.to_timedelta(rng.integers(0, 24 * 3600, size=n), unit="s")
    latest = latest if latest is not None else STUDY_END
    # Data end on the study end date; move later draws back into range.
    late = t > latest
    span = (latest - pd.Timestamp(latest.year, 1, 1)).days
    t[late] = pd.Timestamp(latest.year, 1, 1) + pd.to_timedelta(rng.integers(0, span, late.sum()), unit="D") \
        + pd.to_timedelta(rng.integers(0, 24 * 3600, late.sum()), unit="s")
    return pd.DatetimeIndex(t)


def _reflect(a, lo=18, hi=99):
    """Fold values outside [lo, hi] back inside, so no age piles up at a bound."""
    a = np.where(a > hi, 2 * hi - a, a)
    return np.clip(np.where(a < lo, 2 * lo - a, a), lo, hi)


def _ages(rng, pathogen, sex):
    """Ages per row, shifted per pathogen so the median matches Figure 3A."""
    n = len(pathogen)
    age = np.empty(n)
    for p in np.unique(pathogen):
        idx = np.flatnonzero(pathogen == p)
        infant = rng.random(len(idx)) < INFANT_SHARE.get(p, 0.02)
        adult = _reflect(rng.normal(T.MEDIAN_AGE[p], 17, len(idx)))
        if p == "E. coli":  # young women (Figure 3B/C): urinary source
            young = (sex[idx] == "Female") & (rng.random(len(idx)) < 0.15)
            adult[young] = rng.uniform(18, 40, young.sum())
        a = np.where(infant, rng.uniform(0, 2, len(idx)), adult)
        for _ in range(4):  # nudge the adult part until the median matches
            a[~infant] = _reflect(a[~infant] + T.MEDIAN_AGE[p] - np.median(a))
        age[idx] = a
    return np.floor(age).astype(int)


def _final_rows(rng):
    counts, _pop = yearly_counts()
    year = np.concatenate([np.repeat(y, counts.loc[y].sum()) for y in counts.index])
    pathogen = np.concatenate([np.repeat(counts.columns, counts.loc[y].to_numpy()) for y in counts.index])
    n = len(year)
    collect = _dates(rng, year)

    male = rng.random(n) < np.array([MALE_SHARE.get(p, 0.52) for p in pathogen])
    sex = np.where(male, "Male", "Female")
    age = _ages(rng, pathogen, sex)

    # Acquisition per year matches Figure S3B; hospital-acquired favours the
    # species in HOSPITAL_WEIGHT.
    acq = np.full(n, C.ACQUISITIONS[0], dtype=object)
    for y in T.YEARS:
        idx = np.flatnonzero(year == y)
        w = np.array([HOSPITAL_WEIGHT.get(p, 1.0) for p in pathogen[idx]])
        n_ha = round(T.HOSPITAL_ACQUIRED[y] * len(idx))
        n_hca = round((T.HOSPITAL_OR_HEALTHCARE[y] - T.HOSPITAL_ACQUIRED[y]) * len(idx))
        ha = rng.choice(idx, n_ha, replace=False, p=w / w.sum())
        acq[ha] = C.ACQUISITIONS[2]
        rest = np.setdiff1d(idx, ha)
        acq[rng.choice(rest, n_hca, replace=False)] = C.ACQUISITIONS[1]

    # 23,743 patients: every row gets its own patient, then the surplus rows are
    # given the patient of a row with a different pathogen (never the same
    # pathogen and year, which the final step would merge).
    patient = np.arange(n)
    surplus = rng.choice(n, n - T.PATIENTS, replace=False)
    owners = np.setdiff1d(np.arange(n), surplus)
    taken = {(patient[i], pathogen[i], year[i]) for i in owners}
    for i in surplus:
        while True:
            j = rng.choice(owners)
            key = (patient[j], pathogen[i], year[i])
            if pathogen[j] != pathogen[i] and key not in taken:
                patient[i] = patient[j]
                taken.add(key)
                break

    # 30-day mortality per year matches Figure 6C: the six species with their
    # own panel follow their yearly points, and the rest share what remains of
    # the overall yearly rate in proportion to SPECIES_MORTALITY. Isolates from
    # the last 30 days have no known outcome.
    known = collect <= STUDY_END - pd.Timedelta(days=30)
    death = np.zeros(n, dtype=bool)
    for yi, y in enumerate(T.YEARS):
        idx = np.flatnonzero((year == y) & known)
        total = round(T.MORTALITY[y] / 100 * len(idx))
        rest = idx
        for p, rates in T.SPECIES_MORTALITY_TREND.items():
            sp = idx[pathogen[idx] == p]
            rate = rates[yi] if rates[yi] is not None else T.SPECIES_MORTALITY[p]
            k = min(round(rate / 100 * len(sp)), len(sp))
            death[rng.choice(sp, k, replace=False)] = True
            total -= k
            rest = rest[pathogen[rest] != p]
        w = np.array([T.SPECIES_MORTALITY[p] for p in pathogen[rest]])
        if total < 0 or total > len(rest):
            raise ValueError(f"{y}: Figure 6C species rates do not fit the overall rate")
        death[rng.choice(rest, total, replace=False, p=w / w.sum())] = True

    return pd.DataFrame({
        "COLLECT_DTM": collect, "YEAR": year, "PATHOGEN": pathogen, C.PATIENT_COL: patient,
        "NAGE_YR": age, "GENDER": sex, C.ACQUISITION_COL: acq,
        "_known": known, "_death": death, C.LINKED_COL: True, C.POLYMICROBIAL_COL: False,
    })


def _copies(rng, final, n, days, allow_2022=True):
    """Later isolates of the same patient and species, ``days`` after a final row."""
    lo, hi = days
    latest = STUDY_END - pd.Timedelta(days=hi)
    ok = final.COLLECT_DTM <= latest
    if not allow_2022:  # stay in the same calendar year
        ok &= (final.COLLECT_DTM.dt.month <= 10) & (final.YEAR < 2022)
    base = final[ok].sample(n, random_state=rng.integers(1 << 31))
    out = base.copy()
    out["COLLECT_DTM"] = base.COLLECT_DTM + pd.to_timedelta(rng.integers(lo, hi + 1, n), unit="D")
    out["YEAR"] = out.COLLECT_DTM.dt.year
    return out


def _excluded(rng, n, pathogen, next_patient, **cols):
    """Rows for new patients that a cohort step removes."""
    year = rng.choice(T.YEARS, size=n)
    sex = np.where(rng.random(n) < 0.52, "Male", "Female")
    collect = _dates(rng, year)
    return pd.DataFrame({
        "COLLECT_DTM": collect, "YEAR": collect.year, "PATHOGEN": pathogen,
        C.PATIENT_COL: np.arange(next_patient, next_patient + n),
        "NAGE_YR": np.clip(rng.normal(64, 19, n), 0, 100).astype(int), "GENDER": sex,
        C.ACQUISITION_COL: rng.choice(C.ACQUISITIONS, n, p=[0.6, 0.17, 0.23]),
        "_known": collect <= STUDY_END - pd.Timedelta(days=30),
        "_death": rng.random(n) < 0.13, C.LINKED_COL: True, C.POLYMICROBIAL_COL: False, **cols,
    })


def make_cohort(seed=42):
    """Raw isolates (indexed by ``PBLC_NBR``) that reduce to the published cohort."""
    rng = np.random.default_rng(seed)
    F = T.FLOW
    final = _final_rows(rng)
    nxt = final[C.PATIENT_COL].max() + 1
    weights = np.array(list(T.SPECIES_COUNTS.values()), dtype=float)
    pick = lambda n: rng.choice(list(T.SPECIES_COUNTS), size=n, p=weights / weights.sum())  # noqa: E731

    parts = [
        final,
        # A second infection with the same species later in the same year: an
        # index isolate, dropped by the one-per-year step.
        _copies(rng, final, F["repeat_in_year"], (31, 60), allow_2022=False),
        # Repeat cultures within the 30-day episode: dropped as non-index.
        _copies(rng, final, F["non_index"], (1, 29)),
    ]
    # Polymicrobial episodes: pairs of different species in one patient.
    half = F["polymicrobial"] // 2
    a, b = pick(half), pick(half)
    clash = a == b
    b[clash] = np.where(a[clash] == "E. coli", "S. aureus", "E. coli")
    poly = _excluded(rng, half, a, nxt, **{C.POLYMICROBIAL_COL: True})
    poly2 = poly.assign(PATHOGEN=b)
    parts += [poly, poly2]
    nxt += half
    parts.append(_excluded(rng, F["cons"], "CoNS", nxt))
    nxt += F["cons"]
    parts.append(_excluded(rng, F["unknown_species"], "Unknown", nxt))
    nxt += F["unknown_species"]
    unlinked = _excluded(rng, F["unlinked"], pick(F["unlinked"]), nxt, **{C.LINKED_COL: False})
    parts.append(unlinked)

    df = pd.concat(parts, ignore_index=True)
    n = len(df)
    assert n == F["raw"], n
    pathogen = df.PATHOGEN.to_numpy()
    # Unlinked isolates have no AHS data: no demographics, onset or outcomes.
    linked = df[C.LINKED_COL].to_numpy()

    def organism(p):
        if p == "CoNS":
            return rng.choice(CONS_NAMES)
        if p == "Unknown":
            return UNKNOWN_NAME
        return rng.choice(ORGANISM_NAMES.get(p, [PATHOGEN_NAME[p]]))

    # One ORGANISM per patient and pathogen, so copies keep the same species.
    names = {}
    df["ORGANISM"] = [names.setdefault((pt, p), organism(p)) for pt, p in zip(df[C.PATIENT_COL], pathogen)]
    month = df.COLLECT_DTM.dt.month
    out = pd.DataFrame({
        "COLLECT_DTM": df.COLLECT_DTM, "YEAR": df.YEAR, "MONTH": month,
        "QUARTER": (month - 1) // 3 + 1, "QUADRIMESTER": (month - 1) // 4 + 1,
        "NAGE_YR": df.NAGE_YR.where(linked), "GENDER": df.GENDER.where(linked),
        C.ACQUISITION_COL: df[C.ACQUISITION_COL].where(linked),
        "HOSPITAL_ONSET_72H": (df[C.ACQUISITION_COL] == C.ACQUISITIONS[2]).where(linked),
        "CURRENT_PT_FACILITY": rng.choice(list(FACILITY_WEIGHTS), size=n, p=list(FACILITY_WEIGHTS.values())),
        "ENCR_GRP": rng.choice(ENCR_GROUPS, size=n, p=[0.5, 0.35, 0.1, 0.05]),
        "ORG_GROUP": [LEGACY_GROUP.get(p, "Coagulase negative Staphylococcus" if p == "CoNS"
                                       else PATHOGEN_NAME.get(p, "Unknown")) for p in pathogen],
        "ORGANISM": df.ORGANISM,
        C.PATIENT_COL: df[C.PATIENT_COL].to_numpy(),
        C.LINKED_COL: linked,
        C.POLYMICROBIAL_COL: df[C.POLYMICROBIAL_COL].to_numpy(),
    })
    out["NAGE_YR"] = out.NAGE_YR.astype("Int64")
    out["AGE_GRP"] = [None if pd.isna(a) else (f"{a // 10 * 10:02d}-{a // 10 * 10 + 9:02d}"
                                                if a < 90 else "90+")
                      for a in out.NAGE_YR]
    out["YEAR_MONTH"] = [f"{y}-{m:02d}" for y, m in zip(out.YEAR, out.MONTH)]

    # Antibiograms: drugs outside a pathogen's panel stay untested (None).
    # Assumed: resistance drifts up about 40% over the period.
    trend = 0.8 + 0.4 * (out.YEAR.to_numpy() - T.YEARS[0]) / (T.YEARS[-1] - T.YEARS[0])
    drugs = {d: np.full(n, None, dtype=object) for d in C.DRUGS}
    for p, panel in PANELS.items():
        idx = np.flatnonzero(pathogen == p)
        for drug, r_rate in panel.items():
            tested = rng.random(len(idx)) < 0.92
            p_r = np.clip(r_rate * trend[idx], 0, 0.99)
            u = rng.random(len(idx))
            values = np.where(u < p_r, "R", np.where(u < p_r + 0.02, "I", "S"))
            drugs[drug][idx[tested]] = values[tested]
    out = pd.concat([out, pd.DataFrame(drugs, index=out.index)], axis=1)

    # Death columns, consistent with the calibrated 30-day deaths. Unknown
    # outcome (None) for unlinked isolates and the last 30 days of the study.
    known = df._known.to_numpy() & linked
    death30 = df._death.to_numpy() & known
    later = ~death30 & known & (rng.random(n) < 0.12)
    days = np.where(death30, rng.integers(0, 31, n), np.where(later, rng.integers(31, 366, n), -1))
    out["OUTCOME: DAYS_TO_DEATH"] = np.where(days >= 0, days, np.nan)
    for col, limit in DEATH_COLS:
        out[f"OUTCOME: {col}"] = pd.Series((days >= 0) & (days <= limit), dtype=object).where(known, None)

    out["SYNTHETIC"] = True
    out.index = pd.Index(rng.choice(np.arange(10**7, 10**8), size=n, replace=False), name="PBLC_NBR")
    return out.sort_values("COLLECT_DTM")


def make_population():
    """Daily population, constant within each year at the calibrated value."""
    _counts, pop = yearly_counts()
    dates = pd.date_range(f"{T.YEARS[0]}-01-01", f"{T.YEARS[-1]}-12-31", freq="D")
    return pd.DataFrame({"DATE": dates, "CALGARY_POPULATION": [round(pop[d.year]) for d in dates]})


def make_age_standardized():
    """Age-standardized incidence per organism: the Figure 2 values as read."""
    df = pd.DataFrame(T.SPECIES_TREND, index=pd.Index(T.YEARS, name="YEAR"))
    return df[[key for key, *_rest in C.PATHOGENS]].reset_index()


def make_age_sex_incidence():
    """Incidence by age group and sex for selected pathogens: Figure 3C as read."""
    rows = [
        {"YEAR": y, "ORGANISM": p, "AGE_GROUP": group, "SEX": sex, "RATE": r}
        for (p, group), by_sex in T.AGE_SEX_INCIDENCE.items()
        for sex, rates in by_sex.items()
        for y, r in zip(T.YEARS, rates) if r is not None
    ]
    return pd.DataFrame(rows)


def make_treatment_by_day():
    """Patients by treatment category and day: Figure 6A as read."""
    return pd.DataFrame([
        {"DAY": day, "CATEGORY": cat, "PATIENTS": n}
        for day, counts in T.TREATMENT_BY_DAY.items()
        for cat, n in zip(T.TREATMENT_CATEGORIES, counts)
    ])


def make_treatment_72h():
    """Treatment in the first 72 hours by pathogen group: Figure 6B as read."""
    return pd.DataFrame([
        {"GROUP": g, "OUTCOME": o, "PERCENT": v}
        for g, values in T.TREATMENT_72H.items()
        for o, v in zip(T.TREATMENT_72H_OUTCOMES, values)
    ])


def minimal_extract(cohort):
    """Only the columns the Overview tab needs (``C.MINIMAL_COLUMNS``), as in docs/data-requirements.md."""
    return cohort[C.MINIMAL_COLUMNS + ["SYNTHETIC"]]


def without_drugs(cohort):
    """The cohort extract never carries resistance: that is the separate MIC table."""
    return cohort.drop(columns=[d for d in C.DRUGS if d in cohort.columns])


# Assumed: one generic susceptible breakpoint per drug (mg/L) for turning the
# synthetic S/I/R into MICs. Real breakpoints depend on the organism; these only
# give each drug a plausible dilution range.
GENERIC_BREAKPOINT = {
    "Ampicillin": 8, "Amoxicillin": 8, "Amoxicillin-clavulanate": 8, "Penicillin": 0.06, "Cloxacillin": 2,
    "Piperacillin-tazobactam": 16, "Cefazolin": 2, "Ceftriaxone": 1, "Ceftazidime": 4, "Cefepime": 2,
    "Cefoxitin": 8, "Cefuroxime": 8, "Meropenem": 1, "Ertapenem": 0.5,
    "Gentamicin": 4, "Tobramycin": 4, "Amikacin": 16,
    "Ciprofloxacin": 0.25, "Levofloxacin": 0.5, "Moxifloxacin": 0.5,
    "Trimethoprim-sulfamethoxazole": 2, "Nitrofurantoin": 32,
    "Erythromycin": 0.25, "Clindamycin": 0.25, "Vancomycin": 2, "Daptomycin": 1, "Linezolid": 2,
    "Tetracycline": 2, "Doxycycline": 2,
    "Fluconazole": 2, "Voriconazole": 0.12, "Posaconazole": 0.06, "Itraconazole": 0.12,
    "Caspofungin": 0.25, "Micafungin": 0.06, "Anidulafungin": 0.12, "Amphotericin B": 1,
    "5-Fluorocytosine": 4,
}


# Doubling dilutions below 1 mg/L as labs report them.
_BELOW_ONE = {-1: "0.5", -2: "0.25", -3: "0.12", -4: "0.06", -5: "0.03", -6: "0.015", -7: "0.008",
              -8: "0.004", -9: "0.002"}


def _dilution(k):
    """Label of the doubling dilution 2**k mg/L."""
    return str(2 ** k) if k >= 0 else _BELOW_ONE[k]


def make_mic_table(cohort, seed=42):
    """The organism-free MIC table: final-cohort isolates, MICs only, no other column, rows shuffled.

    Each synthetic S/I/R becomes an MIC on a doubling dilution around the
    drug's generic breakpoint b: S at b/8 (reported as <=), b/4, b/2 or b; I at
    2b; R at 4b or above the range (>4b). Then the S/I/R is dropped.
    """
    rng = np.random.default_rng(seed + 1)
    final, _flow = build_cohort(cohort)
    drugs = [d for d in C.DRUGS if d in final.columns and final[d].notna().any()]
    out = {}
    for d in drugs:
        k = int(np.round(np.log2(GENERIC_BREAKPOINT.get(d, 1))))
        sir = final[d].to_numpy(dtype=object)
        s_labels = [f"<={_dilution(k - 3)}", _dilution(k - 2), _dilution(k - 1), _dilution(k)]
        r_labels = [_dilution(k + 2), f">{_dilution(k + 2)}"]
        mic = np.full(len(sir), None, dtype=object)
        is_s, is_i, is_r = sir == "S", sir == "I", sir == "R"
        mic[is_s] = rng.choice(s_labels, size=is_s.sum(), p=[0.35, 0.3, 0.2, 0.15])
        mic[is_i] = _dilution(k + 1)
        mic[is_r] = rng.choice(r_labels, size=is_r.sum(), p=[0.4, 0.6])
        out[d] = mic
    table = pd.DataFrame(out).assign(**{resistance.SYNTHETIC: True})
    table.insert(0, resistance.ID, [f"SYN{i:06d}" for i in range(1, len(table) + 1)])
    return resistance.clean(table, seed=seed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--force", action="store_true", help="Overwrite existing files.")
    parser.add_argument("--full", action="store_true",
                        help="Write every cohort column and table, for the hidden tabs; by default only "
                             "the minimum extract for the Overview tab. The MIC table is written either way.")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    data_fn = args.out_dir / "APL-dashboard-data.parquet"
    pop_fn = args.out_dir / "population.parquet"
    mic_fn = args.out_dir / "mic-isolates.csv"
    tables = {
        args.out_dir / "age-standardized-incidence.csv": make_age_standardized,
        args.out_dir / "age-sex-incidence.csv": make_age_sex_incidence,
        args.out_dir / "treatment-by-day.csv": make_treatment_by_day,
        args.out_dir / "treatment-72h.csv": make_treatment_72h,
    }
    for fn in [data_fn, pop_fn, mic_fn, *tables]:
        if fn.exists() and not args.force:
            raise SystemExit(f"{fn} already exists; pass --force to overwrite it.")

    full = make_cohort(seed=args.seed)
    make_mic_table(full, seed=args.seed).to_csv(mic_fn, index=False)
    cohort = without_drugs(full) if args.full else minimal_extract(full)
    if not args.full:
        # Tables from a previous --full run would feed the hidden tabs.
        for fn in tables:
            fn.unlink(missing_ok=True)
    cohort.to_parquet(data_fn)
    make_population().to_parquet(pop_fn)
    if args.full:
        for fn, make in tables.items():
            make().to_csv(fn, index=False)
    logging.info("wrote %s (%d synthetic isolates, %d columns), the MIC table and the population to %s",
                 data_fn, len(cohort), cohort.shape[1], args.out_dir)


if __name__ == "__main__":
    main()
