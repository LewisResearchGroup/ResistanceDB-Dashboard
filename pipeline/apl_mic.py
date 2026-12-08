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
   companions of another isolate (``IS_COMPANION``). The organism is not read:
   the export is the bloodstream genomics collection, already almost entirely
   the 16 study pathogens, and PathNet Classic rows (2006-2009) leave
   ``ORG_LONG_NAME`` empty, so selecting on it dropped those years.
   The one-isolate-per-patient-and-year step cannot be applied: the export has
   no patient or date.
2. Drugs: antibiotics in ``constants.DRUGS``, after mapping name variants
   (``ANTIBIOTIC_NAMES``). Screens and flags (cefoxitin screen, inducible
   clindamycin, ESBL, high-level aminoglycoside screens, ...) are dropped.
3. MICs: the ``MIC`` column only (``INTERP`` and ``KB`` are ignored), so an
   MIC the lab reported no category for is kept as measured (about 1%: mostly
   S. aureus penicillin without a beta-lactamase test and ESBL E. coli
   amoxicillin-clavulanate; see the README's open questions). A leading
   ``V`` (PathNet Classic results) is removed, and a leading zero added where
   PathNet Classic left it out (``<=.5`` becomes ``<=0.5``); values that are not MICs
   (``Neg``, ``Pos``, ``Syn-S``, ``CODE N/A``, ...) are dropped.
4. Where an isolate has two different MICs for a drug (for example an
   automated result and a gradient strip), the higher one is kept in this
   table, which gives the charts one value per isolate. With
   ``--measurements-out`` every measurement is also written, repeats kept
   (identical ones too), and the downloads are built from that.

With ``--zones-out`` it also writes the Kirby-Bauer table, the same way from
the ``KB`` column: zone diameters in whole mm for the same isolates and drugs.
A leading ``K`` or ``V`` before a whole number (PathNet Classic, 2006-2009:
``K25``) is removed, as the ``V`` of its MICs is; ``V.12`` and the like stay
out, being MICs in the wrong column. Values that are not a diameter (``N``, ``P``, ``Y``, ...) and diameters under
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
    # PathNet Classic (2006-2009) filed the Vitek ceftriaxone MIC under this
    # name (full dilution series, <=1 to >=64) and left the plain Ceftriaxone
    # line as CODE N/A, so it is the ceftriaxone MIC of those years, not a
    # positive/negative screen. No isolate has both.
    "CEFTRIAXONE SCREEN": "Ceftriaxone",
    # From 2021 the lab reports amoxicillin-clavulanate under two names, never
    # on the same isolate as the plain name (used 2006 to early 2021):
    # - (PO): the Vitek GNB MIC, the same test and scale as the plain name, so
    #   the MIC series runs on unbroken; the lab calls it S/I/R for oral use.
    # - (IV): the AC/CZ disk zone, the lab's call for IV use. Its GNB line
    #   holds no value, only that call (copied from the disk in 99% of
    #   isolates), and is dropped here for having neither MIC nor zone.
    # Both map to one drug, so from 2021 one download row holds the oral MIC
    # and the IV disk zone, which the lab may call differently (one isolate: MIC 4
    # S oral, 20 mm R IV). Nothing is wrong, since no S/I/R is published; see
    # the README's open questions. Decided 2026-12-07: keep them merged.
    "Amoxicillin-clavulanate (PO)": "Amoxicillin-clavulanate",
    "Amoxicillin-clavulanate (IV)": "Amoxicillin-clavulanate",
}

def _read(path):
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str)


def _flag(col):
    return col.astype("string").str.strip().str.lower().isin(["true", "1", "yes"])


def select_isolates(isolates):
    """IDs of index, non-companion isolates."""
    keep = isolates[_flag(isolates["INDEX_30DAYS"]) & ~_flag(isolates["IS_COMPANION"])]
    logging.info("isolates: %d, of which %d index and not companions", len(isolates), len(keep))
    return set(keep.isolate_id)


def mic_measurements(ast, ids):
    """Every MIC measurement of the selected isolates, cleaned: (isolate, drug, MIC), repeats kept."""
    df = ast[ast.isolate_id.isin(ids) & ast.MIC.notna() & ast.ANTIBIOTIC.notna()]
    mic = (df.MIC.astype("string").str.replace(" ", "", regex=False).str.replace(r"^V", "", regex=True)
           .str.replace(r"^([<>=]*)\.", r"\g<1>0.", regex=True))
    df = df.assign(drug=df.ANTIBIOTIC.str.strip().replace(ANTIBIOTIC_NAMES), mic=mic)
    dropped = df[~df.drug.isin(C.DRUGS)].ANTIBIOTIC.value_counts()
    logging.info("dropped %d results of %d screens or flags not in constants.DRUGS: %s",
                 dropped.sum(), len(dropped), ", ".join(dropped.index[:12]))
    df = df[df.drug.isin(C.DRUGS)]
    is_mic = df.mic.str.match(resistance._MIC_RE.pattern).fillna(False).astype(bool)
    logging.info("dropped %d values that are not MICs: %s", (~is_mic).sum(),
                 df.mic[~is_mic].value_counts().head(8).to_dict())
    return df[is_mic][["isolate_id", "drug", "mic"]].reset_index(drop=True)


def mic_long(ast, ids):
    """Rows of (isolate, drug, MIC) for the selected isolates, one per isolate and drug (the highest)."""
    df = mic_measurements(ast, ids)
    keys = [resistance.mic_key(m) for m in df.mic]
    df = df.assign(value=[k[0] for k in keys], rank=[k[1] for k in keys])
    df = df.sort_values(["value", "rank"]).drop_duplicates(["isolate_id", "drug"], keep="last")
    return df[["isolate_id", "drug", "mic"]]


def zone_measurements(ast, ids):
    """Every zone diameter of the selected isolates, cleaned: (isolate, drug, zone mm), repeats kept."""
    df = ast[ast.isolate_id.isin(ids) & ast.KB.notna() & ast.ANTIBIOTIC.notna()]
    df = df.assign(drug=df.ANTIBIOTIC.str.strip().replace(ANTIBIOTIC_NAMES),
                   zone=pd.to_numeric(df.KB.astype("string").str.strip()
                                      .str.replace(r"^[KV](?=\d+$)", "", regex=True), errors="coerce"))
    df = df[df.drug.isin(C.DRUGS)]
    bad = df.zone.isna() | (df.zone % 1 != 0)
    logging.info("zones: dropped %d values that are not a diameter in mm: %s", bad.sum(),
                 df.KB[bad].astype(str).value_counts().head(8).to_dict())
    df = df[~bad]
    small = df.zone < resistance.ZONE_MIN
    logging.info("zones: dropped %d diameters under %d mm (smaller than the disk)", small.sum(), resistance.ZONE_MIN)
    df = df[~small]
    return df.assign(zone=df.zone.astype(int))[["isolate_id", "drug", "zone"]].reset_index(drop=True)


def zone_long(ast, ids):
    """Rows of (isolate, drug, zone mm) for the selected isolates, one per isolate and drug (the smallest)."""
    df = zone_measurements(ast, ids)
    return df.sort_values("zone").drop_duplicates(["isolate_id", "drug"], keep="first")


def build_zones(ast, isolates):
    """The Kirby-Bauer table: isolate_id and one column of zone diameters (mm) per drug."""
    long = zone_long(ast, select_isolates(isolates))
    wide = long.pivot(index="isolate_id", columns="drug", values="zone").reset_index()
    wide.columns.name = None
    drugs = resistance.drug_order(c for c in wide.columns if c != "isolate_id")
    wide = wide[["isolate_id"] + drugs].sort_values("isolate_id")
    for d in drugs:
        wide[d] = wide[d].astype("Int64")
    return wide


def build(ast, isolates, seed=None):
    ids = select_isolates(isolates)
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
    parser.add_argument("--measurements-out", type=Path, default=None,
                        help="also write every MIC and zone measurement, repeats kept, here "
                             "(isolate_id, drug, mic, zone_mm; one row per measurement), for the downloads")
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
    if args.measurements_out:
        ids = select_isolates(isolates)
        logging.disable(logging.INFO)  # the same drops were logged above
        m = mic_measurements(ast, ids).assign(zone_mm=pd.NA)
        z = zone_measurements(ast, ids).rename(columns={"zone": "zone_mm"}).assign(mic=pd.NA)
        logging.disable(logging.NOTSET)
        allm = pd.concat([m, z])[list(resistance.MEASUREMENT_COLUMNS)]
        allm.to_csv(args.measurements_out, index=False)
        logging.info("wrote %s (%d MIC and %d zone measurements)", args.measurements_out, len(m), len(z))


if __name__ == "__main__":
    main()
