"""Build the analysis cohort from raw isolates, following the manuscript methods.

Steps, in the order of Supplementary Figure S1:

1. ``linked``: keep isolates matched with AHS health records.
2. ``index``: keep the index isolate of each 30-day episode, i.e. the first
   isolate of a species for a patient, and the next one only once more than
   30 days have passed since the last index isolate.
3. ``monomicrobial``: drop isolates from polymicrobial episodes.
4. ``pathogens``: keep the 16 study pathogens; this drops coagulase-negative
   staphylococci (likely contaminants) and unidentified organisms.
5. ``final``: one isolate per pathogen, patient and calendar year (the first),
   which is the unit for incidence.

Each step's input columns are listed in docs/data-requirements.md.
"""

import logging

import numpy as np
import pandas as pd

from . import constants as C

REQUIRED = ["COLLECT_DTM", "YEAR", "ORGANISM", C.PATIENT_COL, C.LINKED_COL, C.POLYMICROBIAL_COL]


def is_cons(organism):
    """Coagulase-negative staphylococci: any Staphylococcus except S. aureus."""
    org = organism.astype("string").fillna("")
    return org.str.startswith("Staphylococcus") & (org != "Staphylococcus aureus") | org.str.contains(
        "coagulase", case=False)


def index_isolates(df):
    """Boolean mask of index isolates (30-day episodes per patient and species)."""
    keys = [C.PATIENT_COL, "ORGANISM"]
    order = df.sort_values(keys + ["COLLECT_DTM"]).index
    s = df.loc[order]
    t = s["COLLECT_DTM"].to_numpy("datetime64[s]").astype(np.int64)
    window = C.EPISODE_DAYS * 86400
    first = ~s.duplicated(keys).to_numpy()
    out = np.zeros(len(s), dtype=bool)
    last = 0
    # Anchoring each window on the last index isolate needs a sequential pass;
    # it is a single loop over the sorted rows.
    for i in range(len(s)):
        if first[i] or t[i] - last > window:
            out[i] = True
            last = t[i]
    return pd.Series(out, index=order).reindex(df.index)


def build_cohort(df):
    """Return (cohort rows with a ``PATHOGEN`` column, counts at each step)."""
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"cohort construction needs columns {missing}; see docs/data-requirements.md")
    flow = {"raw": len(df)}

    df = df[df[C.LINKED_COL].fillna(False).astype(bool)]
    flow["linked"] = len(df)

    df = df[index_isolates(df)]
    flow["index"] = len(df)

    df = df[~df[C.POLYMICROBIAL_COL].fillna(False).astype(bool)]
    flow["monomicrobial"] = len(df)

    pathogen = df["ORGANISM"].map(C.PATHOGEN_OF_ORGANISM)
    cons = is_cons(df["ORGANISM"])
    flow["cons"] = int(cons.sum())
    flow["unknown_species"] = int((pathogen.isna() & ~cons).sum())
    df = df[pathogen.notna()].assign(PATHOGEN=pathogen[pathogen.notna()])
    flow["pathogens"] = len(df)

    df = df.sort_values("COLLECT_DTM").drop_duplicates([C.PATIENT_COL, "PATHOGEN", "YEAR"])
    flow["final"] = len(df)
    # Counted here, before aggregate.prepare keeps only the study years: on the
    # APL cohort this is 22,684, three more than the 22,681 patients with an
    # infection in 2006-2022, because three patients' only qualifying infection
    # was in 2005. Kept as is (decided 2026-12-04); see README "What is published".
    flow["patients"] = int(df[C.PATIENT_COL].nunique())

    logging.info("cohort: %s", ", ".join(f"{k} {v:,}" for k, v in flow.items()))
    return df, flow
