"""The MIC table: one row per isolate, its de-identified ID and one MIC column per drug.

The table is submitted separately from the cohort extract:

- the only columns allowed are ``isolate_id`` (the de-identified isolate ID of
  the source export) and drugs in ``constants.DRUGS``, each holding the MIC as
  reported (for example ``<=0.25``, ``2`` or ``>32``). Anything else
  (organism, patient, date or year) is refused, not dropped, so a wrong file is
  noticed;
- there is no interpretation: S/I/R values are refused too. Breakpoints
  depend on the organism, which this table does not have.

The table has no organism, but ``isolate_id`` is the key of the de-identified
export, so anyone holding that export can link an MIC back to its species.

The website gets the summaries built here (per drug, the isolates tested and
the MIC distribution) and, for download, one file per drug with ``isolate_id``
and that drug's MIC (``drug_files``).
"""

import logging
import re
from pathlib import Path

import pandas as pd

from . import constants as C

_MIC_RE = re.compile(r"^(<=|>=|<|>|=)?([0-9]*\.?[0-9]+)$")
ID = "isolate_id"
# Optional marker column (all true) for a synthetic table, so the website can
# label its downloads; it carries no information about any isolate.
SYNTHETIC = "SYNTHETIC"


def drug_order(drugs):
    """Drugs in ``constants.DRUG_ORDER`` (by class), any others alphabetically after."""
    drugs = set(drugs)
    return [d for d in C.DRUG_ORDER if d in drugs] + sorted(drugs - set(C.DRUG_ORDER))


def _text(col):
    return col.astype("string").str.replace(" ", "", regex=False).replace("", pd.NA)


def validate(df):
    """Refuse any column that is not the isolate ID or a drug, and any value that is not an MIC."""
    extra = [c for c in df.columns if c not in C.DRUGS and c not in (ID, SYNTHETIC)]
    if extra:
        raise ValueError(
            "the MIC table may only hold isolate_id and one column per drug in constants.DRUGS, "
            f"so it carries no organism, patient or date; found {extra}")
    if ID in df.columns and df[ID].duplicated().any():
        raise ValueError(f"{ID} repeats: {sorted(df[ID][df[ID].duplicated()].astype(str).unique())[:5]}")
    for d in [c for c in df.columns if c not in (ID, SYNTHETIC)]:
        bad = sorted(v for v in set(_text(df[d]).dropna()) if not _MIC_RE.match(v))
        if bad:
            raise ValueError(f"{d} holds values that are not MICs (only MICs, no S/I/R): {bad[:5]}")


def clean(df, seed=None):
    """Validated table: ID first, drugs in display order, spaces removed, untested rows dropped, rows shuffled."""
    validate(df)
    drugs = drug_order(c for c in df.columns if c not in (ID, SYNTHETIC))
    out = pd.DataFrame({d: _text(df[d]).to_numpy() for d in drugs})
    keep = out.notna().any(axis=1).to_numpy()
    if ID in df.columns:
        out.insert(0, ID, df[ID].astype("string").to_numpy())
    out = out[keep].sample(frac=1, random_state=seed).reset_index(drop=True)
    if SYNTHETIC in df.columns:
        out[SYNTHETIC] = True
    return out


def read_table(path):
    """Read the table (CSV or Parquet) as text, so MICs such as ``<=0.25`` are kept as given."""
    path = Path(path)
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str)
    return clean(df)


def mic_key(label):
    """Sort key for an MIC label: by value, then ``<=``/``<`` before the plain value before ``>``."""
    m = _MIC_RE.match(label)
    rank = {"<=": 0, "<": 0, None: 1, "=": 1, ">=": 2, ">": 2}[m.group(1)]
    return float(m.group(2)), rank


def drug_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def drug_files(table, out_dir):
    """Write one CSV per drug: ``isolate_id`` (when the table has it) and the drug's MIC, tested isolates only."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.csv"):
        old.unlink()
    ids = [ID] if ID in table.columns else []
    for d in drug_order(c for c in table.columns if c in C.DRUGS):
        part = table[ids + [d]].dropna(subset=[d])
        if not part.empty:
            part.sort_values(ids or [d]).to_csv(out_dir / f"{drug_slug(d)}.csv", index=False)


def summarize(table):
    """Per-drug MIC summaries for the Resistance tab."""
    drugs = []
    for d in drug_order(c for c in table.columns if c in C.DRUGS):
        values = table[d].dropna()
        if values.empty:
            continue
        counts = values.value_counts()
        dist = [[label, int(counts[label])] for label in sorted(counts.index, key=mic_key)]
        drugs.append({
            "name": d, "abbr": C.DRUG_ABBR.get(d, d[:3].upper()), "tested": int(len(values)),
            # The drug's download, written by drug_files under data/mic/.
            "file": f"mic/{drug_slug(d)}.csv",
            # [MIC label, isolates], lowest to highest
            "dist": dist,
        })
    tested = table[[c for c in table.columns if c in C.DRUGS]].notna().sum(axis=1)
    logging.info("MIC table: %d isolates, %d drugs", len(table), len(drugs))
    return {
        "synthetic": SYNTHETIC in table.columns,
        "isolates": int((tested > 0).sum()),
        "medianTested": float(tested[tested > 0].median()) if (tested > 0).any() else 0.0,
        "drugs": drugs,
    }
