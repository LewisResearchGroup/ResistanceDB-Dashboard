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

Kirby-Bauer disk diffusion results come in a second table of the same shape
(``isolate_id`` and one column per drug), holding zone diameters in whole
millimetres instead of MICs (``read_zone_table``). Many isolates have a zone
and no MIC for a drug, or both.

The website gets the summaries built here (per drug, the isolates tested and
the MIC and zone distributions) and, for download, one file per drug with
``isolate_id``, the MIC and the zone diameter (``drug_files``).
"""

import logging
import re
from pathlib import Path

import pandas as pd

from . import constants as C

_MIC_RE = re.compile(r"^(<=|>=|<|>|=)?([0-9]*\.?[0-9]+)$")
ID = "isolate_id"
# Zone diameters: whole millimetres, from 6 (the disk itself, no zone) up.
ZONE_MIN, ZONE_MAX = 6, 99
# Columns of each drug's download.
DOWNLOAD_COLUMNS = [ID, "mic", "zone_mm"]
# Optional marker column (all true) for a synthetic table, so the website can
# label its downloads; it carries no information about any isolate.
SYNTHETIC = "SYNTHETIC"


def drug_order(drugs):
    """Drugs alphabetically, ignoring case: the order of the Resistance table and the files."""
    return sorted(set(drugs), key=lambda d: (d.casefold(), d))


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
    """Sort key for an MIC label: by value, then ``<``, ``<=``, plain, ``>=``, ``>``.

    Every qualifier has its own rank, and the label itself breaks any tie left
    (``16`` and ``=16``), so the order never depends on the order of the input.
    """
    m = _MIC_RE.match(label)
    rank = {"<": 0, "<=": 1, None: 2, "=": 2, ">=": 3, ">": 4}[m.group(1)]
    return float(m.group(2)), rank, label


def drug_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def read_zone_table(path):
    """The Kirby-Bauer table: ``isolate_id`` and one column per drug of zone diameters in whole mm."""
    path = Path(path)
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str)
    extra = [c for c in df.columns if c not in C.DRUGS and c != ID]
    if extra or ID not in df.columns:
        raise ValueError(f"the zone table may only hold {ID} and one column per drug in constants.DRUGS; found {extra}")
    if df[ID].duplicated().any():
        raise ValueError(f"{ID} repeats in the zone table")
    out = pd.DataFrame({ID: df[ID].astype("string")})
    for d in drug_order(c for c in df.columns if c != ID):
        text = _text(df[d])
        mm = pd.to_numeric(text, errors="coerce")
        bad = sorted(set(text[text.notna() & (mm.isna() | (mm % 1 != 0) | (mm < ZONE_MIN) | (mm > ZONE_MAX))]))
        if bad:
            raise ValueError(f"{d} holds values that are not zone diameters in whole mm: {bad[:5]}")
        out[d] = mm.astype("Int64")
    return out[out.drop(columns=ID).notna().any(axis=1)].reset_index(drop=True)


def _drugs(table, zones):
    cols = [c for c in table.columns if c in C.DRUGS]
    if zones is not None:
        cols += [c for c in zones.columns if c in C.DRUGS]
    return drug_order(cols)


def drug_files(table, out_dir, zones=None):
    """One CSV per drug: ``isolate_id``, MIC and zone diameter (mm), isolates with either.

    Every file has the same three columns, empty where an isolate has no MIC or
    no zone for that drug. A table without ``isolate_id`` (some synthetic ones)
    gives files without it.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.csv"):
        old.unlink()
    has_id = ID in table.columns
    for d in _drugs(table, zones):
        mic = (table[[ID, d]] if has_id else table[[d]]).dropna(subset=[d]) if d in table else pd.DataFrame(columns=[ID, d])
        mic = mic.rename(columns={d: "mic"})
        if zones is not None and d in zones and has_id:
            zone = zones[[ID, d]].dropna(subset=[d]).rename(columns={d: "zone_mm"})
            part = mic.merge(zone, on=ID, how="outer")
        else:
            part = mic.assign(zone_mm=pd.NA)
        if part.empty:
            continue
        cols = DOWNLOAD_COLUMNS if has_id else DOWNLOAD_COLUMNS[1:]
        part[cols].sort_values(cols[0]).to_csv(out_dir / f"{drug_slug(d)}.csv", index=False)


def summarize(table, zones=None):
    """Per-drug MIC and zone diameter summaries for the Resistance tab."""
    drugs = []
    for d in _drugs(table, zones):
        values = table[d].dropna() if d in table else pd.Series(dtype="string")
        zone = zones[d].dropna() if zones is not None and d in zones else pd.Series(dtype="Int64")
        if values.empty and zone.empty:
            continue
        counts = values.value_counts()
        zcounts = zone.value_counts()
        drugs.append({
            "name": d, "abbr": C.DRUG_ABBR.get(d, d[:3].upper()), "tested": int(len(values)),
            # The drug's download, written by drug_files under data/mic/.
            "file": f"mic/{drug_slug(d)}.csv",
            # [MIC label, isolates], lowest to highest; empty when only zones were reported
            "dist": [[label, int(counts[label])] for label in sorted(counts.index, key=mic_key)],
            # Kirby-Bauer: isolates with a zone diameter, and [mm, isolates], smallest first
            "zoneTested": int(len(zone)),
            "zoneDist": [[int(mm), int(zcounts[mm])] for mm in sorted(zcounts.index)],
        })
    tested = table[[c for c in table.columns if c in C.DRUGS]].notna().sum(axis=1)
    zoned = zones[[c for c in zones.columns if c in C.DRUGS]].notna().any(axis=1) if zones is not None else None
    logging.info("MIC table: %d isolates; zones: %d isolates; %d drugs", len(table),
                 0 if zoned is None else int(zoned.sum()), len(drugs))
    return {
        "synthetic": SYNTHETIC in table.columns,
        "isolates": int((tested > 0).sum()),
        "medianTested": float(tested[tested > 0].median()) if (tested > 0).any() else 0.0,
        # Isolates with at least one zone diameter (Kirby-Bauer); 0 without a zone table.
        "zoneIsolates": 0 if zoned is None else int(zoned.sum()),
        "drugs": drugs,
    }
