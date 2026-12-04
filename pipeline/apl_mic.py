"""Build the organism-free MIC table from the APL genomics AST export.

Reads ``ast_results`` (one row per isolate, report line and antibiotic) and
``isolates`` (one row per isolate, with the 30-day episode flags), and writes
the table pipeline/resistance.py expects: one row per isolate, its
``isolate_id`` and one MIC column per drug, nothing else. Run::

    uv run python -m pipeline.apl_mic \\
        --ast /path/to/deidentified/ast_results.parquet \\
        --isolates /path/to/deidentified/isolates.parquet \\
        --out data/mic-isolates.csv

Steps, each logged with its count:

1. Isolates: index isolates of a 30-day episode (``INDEX_30DAYS``), not
   companions of another isolate (``IS_COMPANION``), of one of the 16 study
   pathogens. The organism is used for this selection only and is not written,
   though ``isolate_id`` links back to it in the export.
   The one-isolate-per-patient-and-year step cannot be applied: the export has
   no patient or date.
2. Drugs: antibiotics in ``constants.DRUGS``, after mapping name variants
   (``ANTIBIOTIC_NAMES``). Screens and flags (cefoxitin screen, inducible
   clindamycin, ESBL, high-level aminoglycoside screens, ...) are dropped.
3. MICs: the ``MIC`` column only (``INTERP`` and ``KB`` are ignored). A leading
   ``V`` (PathNet Classic results) is removed; values that are not MICs
   (``Neg``, ``Pos``, ``Syn-S``, ``CODE N/A``, ...) are dropped.
4. Where an isolate has two different MICs for a drug (for example an
   automated result and a gradient strip), the higher one is kept.

With ``--zones-out`` it also writes the Kirby-Bauer table, the same way from
the ``KB`` column: zone diameters in whole mm for the same isolates and drugs.
Values that are not a diameter (``N``, ``P``, ``Y``, ...) and diameters under
6 mm (smaller than the disk, so entry errors) are dropped; where an isolate has
two zones for a drug, the smaller (the more resistant reading) is kept.
"""

import argparse
import logging
from pathlib import Path

import pandas as pd

from . import constants as C
from . import resistance

# ANTIBIOTIC values that name a drug in constants.DRUGS differently.
ANTIBIOTIC_NAMES = {
    "PIPERACILLIN": "Piperacillin",
    "SYNERCID": "Quinupristin-dalfopristin",
    "CEFPODOXIME": "Cefpodoxime",
    "AMPICILLIN/SULBACTAM": "Ampicillin-sulbactam",
    # Never reported on the same isolate as plain amoxicillin-clavulanate: the
    # same test under the oral and intravenous report names.
    "Amoxicillin-clavulanate (PO)": "Amoxicillin-clavulanate",
    "Amoxicillin-clavulanate (IV)": "Amoxicillin-clavulanate",
}

# ORG_LONG_NAME values of the 16 study pathogens, for selecting isolates only.
# Some names are cut at 30 characters in the export.
STUDY_ORGANISMS = {
    "Escherichia coli", "Staphylococcus aureus",
    "Methicillin Resistant Staphylo", "Methicillin Resistant Staphylococcus aureus",
    "Methicillin Sensitive Staphylo",
    "Klebsiella pneumoniae", "Klebsiella pneumoniae complex", "Klebsiella oxytoca",
    "Enterococcus faecalis", "Enterococcus faecium",
    "Vancomycin Resistant Enterococ", "Vancomycin Resistant Enterococcus faecium",
    "Pseudomonas aeruginosa",
    "Group A Streptococcus", "Streptococcus pyogenes (Group A)",
    "Group B Streptococcus", "Streptococcus agalactiae (Group B)",
    "Group C Streptococcus", "Group G Streptococcus",
    "Streptococcus bovis group",  # group D streptococci
} | set(C.PATHOGEN_OF_ORGANISM)


def _read(path):
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str)


def _flag(col):
    return col.astype("string").str.strip().str.lower().isin(["true", "1", "yes"])


def select_isolates(isolates, ast):
    """IDs of index, non-companion isolates of a study pathogen."""
    keep = isolates[_flag(isolates["INDEX_30DAYS"]) & ~_flag(isolates["IS_COMPANION"])]
    logging.info("isolates: %d, of which %d index and not companions", len(isolates), len(keep))
    orgs = ast.dropna(subset=["ORG_LONG_NAME"]).groupby("isolate_id").ORG_LONG_NAME.agg(set)
    study = orgs[orgs.map(lambda names: bool(names & STUDY_ORGANISMS))].index
    ids = keep.isolate_id[keep.isolate_id.isin(study)]
    logging.info("isolates of a study pathogen: %d", len(ids))
    return set(ids)


def mic_long(ast, ids):
    """Rows of (isolate, drug, MIC) for the selected isolates, cleaned and one per isolate and drug."""
    df = ast[ast.isolate_id.isin(ids) & ast.MIC.notna() & ast.ANTIBIOTIC.notna()]
    mic = df.MIC.astype("string").str.replace(" ", "", regex=False).str.replace(r"^V", "", regex=True)
    df = df.assign(drug=df.ANTIBIOTIC.str.strip().replace(ANTIBIOTIC_NAMES), mic=mic)
    dropped = df[~df.drug.isin(C.DRUGS)].ANTIBIOTIC.value_counts()
    logging.info("dropped %d results of %d screens or flags not in constants.DRUGS: %s",
                 dropped.sum(), len(dropped), ", ".join(dropped.index[:12]))
    df = df[df.drug.isin(C.DRUGS)]
    is_mic = df.mic.str.match(resistance._MIC_RE.pattern).fillna(False).astype(bool)
    logging.info("dropped %d values that are not MICs: %s", (~is_mic).sum(),
                 df.mic[~is_mic].value_counts().head(8).to_dict())
    df = df[is_mic]
    keys = [resistance.mic_key(m) for m in df.mic]
    df = df.assign(value=[k[0] for k in keys], rank=[k[1] for k in keys])
    df = df.sort_values(["value", "rank"]).drop_duplicates(["isolate_id", "drug"], keep="last")
    return df[["isolate_id", "drug", "mic"]]


def zone_long(ast, ids):
    """Rows of (isolate, drug, zone mm) for the selected isolates, cleaned and one per isolate and drug."""
    df = ast[ast.isolate_id.isin(ids) & ast.KB.notna() & ast.ANTIBIOTIC.notna()]
    df = df.assign(drug=df.ANTIBIOTIC.str.strip().replace(ANTIBIOTIC_NAMES),
                   zone=pd.to_numeric(df.KB.astype("string").str.strip(), errors="coerce"))
    df = df[df.drug.isin(C.DRUGS)]
    bad = df.zone.isna() | (df.zone % 1 != 0)
    logging.info("zones: dropped %d values that are not a diameter in mm: %s", bad.sum(),
                 df.KB[bad].astype(str).value_counts().head(8).to_dict())
    df = df[~bad]
    small = df.zone < resistance.ZONE_MIN
    logging.info("zones: dropped %d diameters under %d mm (smaller than the disk)", small.sum(), resistance.ZONE_MIN)
    df = df[~small]
    df = df.sort_values("zone").drop_duplicates(["isolate_id", "drug"], keep="first")
    return df.assign(zone=df.zone.astype(int))[["isolate_id", "drug", "zone"]]


def build_zones(ast, isolates):
    """The Kirby-Bauer table: isolate_id and one column of zone diameters (mm) per drug."""
    long = zone_long(ast, select_isolates(isolates, ast))
    wide = long.pivot(index="isolate_id", columns="drug", values="zone").reset_index()
    wide.columns.name = None
    drugs = resistance.drug_order(c for c in wide.columns if c != "isolate_id")
    wide = wide[["isolate_id"] + drugs].sort_values("isolate_id")
    for d in drugs:
        wide[d] = wide[d].astype("Int64")
    return wide


def build(ast, isolates, seed=None):
    ids = select_isolates(isolates, ast)
    long = mic_long(ast, ids)
    wide = long.pivot(index="isolate_id", columns="drug", values="mic").reset_index()
    wide.columns.name = None
    return resistance.clean(wide, seed=seed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ast", type=Path, required=True, help="ast_results.csv or .parquet")
    parser.add_argument("--isolates", type=Path, required=True, help="isolates.csv or .parquet")
    parser.add_argument("--out", type=Path, default=Path("data/mic-isolates.csv"))
    parser.add_argument("--zones-out", type=Path, default=None,
                        help="also write the Kirby-Bauer zone diameter table here")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ast, isolates = _read(args.ast), _read(args.isolates)
    table = build(ast, isolates)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False)
    logging.info("wrote %s (%d isolates, %d drugs)", args.out, len(table), table.shape[1] - 1)
    if args.zones_out:
        zones = build_zones(ast, isolates)
        zones.to_csv(args.zones_out, index=False)
        logging.info("wrote %s (%d isolates, %d drugs)", args.zones_out, len(zones), zones.shape[1] - 1)


if __name__ == "__main__":
    main()
