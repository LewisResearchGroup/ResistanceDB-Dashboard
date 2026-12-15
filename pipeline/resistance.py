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
the MIC and zone distributions, one value per isolate) and, for download, one
file per drug (``drug_files``) with one row per measurement: ``isolate_id``,
the MIC or the zone diameter, the ``method`` that measured it, and a ``note``
where the isolate has more than one measurement for that drug. The
measurements come from a third table (``read_measurements``: ``isolate_id``,
``drug``, ``mic``, ``zone_mm``, ``method``, every repeat kept); without it
each isolate's single MIC and zone are the measurements, with no method.
With it, the summaries also count each drug's measurements by method.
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
# Columns of each drug's download: one row per measurement, MIC or zone. The
# first column holds the isolate's ID for that drug only (pipeline/drug_ids.py)
# in a release, never ``isolate_id``, and is named after the drug, exactly as
# the drug's column in the private crosswalk, so the two join on that name.
VALUE_COLUMNS = ["mic", "zone_mm", "method", "note"]


def download_columns(drug):
    """The header of ``drug``'s download: the drug's name (its ID column), then ``VALUE_COLUMNS``."""
    return [drug, *VALUE_COLUMNS]


def drug_file(drug):
    """The download's file name: the drug's name as in the crosswalk (``Fusidic Acid.csv``)."""
    return f"{drug}.csv"
# Columns of the measurement table (every MIC and zone, repeats kept).
MEASUREMENT_COLUMNS = (ID, "drug", "mic", "zone_mm", "method")
# The method of a measurement, from the panel the lab filed it under
# (pipeline/apl_mic.py, docs/provenance.md), in display order.
METHODS = ("VITEK 2", "MicroScan", "Etest", "Disk diffusion", "Not recorded")
# VITEK 2 writes a trimethoprim-sulfamethoxazole MIC as the sum of the two drugs
# (<=20 is 1/19), the other methods as the trimethoprim part (1). The values are
# kept as reported, and each summed one says so in its note (decided 2026-12-10).
SUMMED_DRUG = "Trimethoprim-sulfamethoxazole"
SUMMED_VALUES = re.compile(r"(<=|>=)?(10|20|40|80|160|320)")
SUMMED_NOTE = "VITEK 2 sum of trimethoprim + sulfamethoxazole"
COUNT_RE = r"\d+ measurements: (\d+ MICs?|\d+ zones?|\d+ MICs?, \d+ zones?)"
# The only text the note column may hold: the isolate's measurement count, e.g.
# "2 measurements: 1 MIC, 1 zone", and/or SUMMED_NOTE, joined by "; ".
NOTE_RE = re.compile(rf"{COUNT_RE}|{COUNT_RE}; {re.escape(SUMMED_NOTE)}|{re.escape(SUMMED_NOTE)}")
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


def read_measurements(path):
    """Every MIC and zone measurement: ``isolate_id``, ``drug``, ``mic``, ``zone_mm``, ``method``, one row each.

    Each row holds exactly one of an MIC or a zone diameter, and a method in
    ``METHODS``. Repeats (the same isolate and drug measured more than once)
    are kept, identical ones too.
    """
    path = Path(path)
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, dtype=str)
    if tuple(df.columns) != MEASUREMENT_COLUMNS:
        raise ValueError(f"the measurement table must have exactly the columns {list(MEASUREMENT_COLUMNS)}; "
                         f"found {list(df.columns)}")
    out = pd.DataFrame({ID: df[ID].astype("string"), "drug": df["drug"].astype("string"),
                        "mic": _text(df["mic"]), "zone_mm": pd.to_numeric(_text(df["zone_mm"]), errors="coerce"),
                        "method": df["method"].astype("string")})
    if not out.method.isin(METHODS).all():
        raise ValueError(f"methods not in {list(METHODS)}: {sorted(set(out.method[~out.method.isin(METHODS)].astype(str)))[:5]}")
    if not out.drug.isin(C.DRUGS).all():
        raise ValueError(f"drugs not in constants.DRUGS: {sorted(set(out.drug[~out.drug.isin(C.DRUGS)]))[:5]}")
    if (out.mic.notna() == out.zone_mm.notna()).any():
        raise ValueError("each measurement row must hold exactly one of an MIC or a zone diameter")
    bad = sorted(v for v in set(out.mic.dropna()) if not _MIC_RE.match(v))
    if bad:
        raise ValueError(f"values that are not MICs: {bad[:5]}")
    z = out.zone_mm.dropna()
    if ((z % 1 != 0) | (z < ZONE_MIN) | (z > ZONE_MAX)).any():
        raise ValueError("zone diameters must be whole mm from 6 to 99")
    out["zone_mm"] = out.zone_mm.astype("Int64")
    return out


def _measurements_from(table, zones):
    """The measurement table implied by one MIC and one zone per isolate (no repeats, no method)."""
    parts = []
    if ID in table.columns:
        mic = table.melt(id_vars=ID, value_vars=[c for c in table.columns if c in C.DRUGS],
                         var_name="drug", value_name="mic").dropna(subset=["mic"])
        parts.append(mic.assign(mic=mic.mic.astype("string"), zone_mm=pd.array([pd.NA] * len(mic), dtype="Int64")))
    if zones is not None:
        zone = zones.melt(id_vars=ID, value_vars=[c for c in zones.columns if c in C.DRUGS],
                          var_name="drug", value_name="zone_mm").dropna(subset=["zone_mm"])
        parts.append(zone.assign(zone_mm=zone.zone_mm.astype("Int64"),
                                 mic=pd.array([pd.NA] * len(zone), dtype="string")))
    parts = [p.assign(method=pd.array([pd.NA] * len(p), dtype="string"))[list(MEASUREMENT_COLUMNS)]
             for p in parts if len(p)]
    return pd.concat(parts) if parts else pd.DataFrame(columns=list(MEASUREMENT_COLUMNS))


def _check_matches(measurements, table, zones):
    """The summaries' single value per isolate must be one of that isolate's measurements, and no more isolates."""
    for kind, wide in (("mic", table), ("zone_mm", zones)):
        if wide is None or ID not in wide.columns:
            continue
        single = (wide.melt(id_vars=ID, value_vars=[c for c in wide.columns if c in C.DRUGS],
                            var_name="drug", value_name=kind).dropna(subset=[kind]))
        m = measurements.dropna(subset=[kind])
        have = set(zip(m[ID], m["drug"], m[kind].astype(str)))
        pairs_m = set(zip(m[ID], m["drug"]))
        pairs_s = set(zip(single[ID], single["drug"]))
        if pairs_m != pairs_s:
            raise ValueError(f"the measurement table and the {kind} table cover different isolates and drugs "
                             f"({len(pairs_m - pairs_s)} only in measurements, {len(pairs_s - pairs_m)} only in the table)")
        missing = [t for t in zip(single[ID], single["drug"], single[kind].astype(str)) if t not in have]
        if missing:
            raise ValueError(f"{kind} values that are not among the isolate's measurements: {missing[:3]}")


def note(n_mic, n_zone):
    """The download's note for an isolate with more than one measurement of a drug, else empty."""
    if n_mic + n_zone < 2:
        return ""
    parts = [f"{n_mic} MIC{'s' if n_mic > 1 else ''}"] if n_mic else []
    parts += [f"{n_zone} zone{'s' if n_zone > 1 else ''}"] if n_zone else []
    return f"{n_mic + n_zone} measurements: {', '.join(parts)}"


def summed(drug, mic, method):
    """Whether this MIC is VITEK 2's sum of trimethoprim and sulfamethoxazole (see ``SUMMED_NOTE``)."""
    return (drug == SUMMED_DRUG and isinstance(method, str) and method == "VITEK 2"
            and isinstance(mic, str) and bool(SUMMED_VALUES.fullmatch(mic)))


def join_note(count, is_summed):
    """A row's note: the measurement count (``note``), then ``SUMMED_NOTE`` if the MIC is summed."""
    return "; ".join(p for p in (count, SUMMED_NOTE if is_summed else "") if p)


def split_note(text):
    """(measurement count, whether it carries ``SUMMED_NOTE``) of a note written by ``join_note``."""
    if text == SUMMED_NOTE:
        return "", True
    if text.endswith("; " + SUMMED_NOTE):
        return text[: -len(SUMMED_NOTE) - 2], True
    return text, False


def _drugs(table, zones):
    cols = [c for c in table.columns if c in C.DRUGS]
    if zones is not None:
        cols += [c for c in zones.columns if c in C.DRUGS]
    return drug_order(cols)


def drug_files(table, out_dir, zones=None, measurements=None, ids=None):
    """One CSV per drug (``drug_file``), one row per measurement: the drug's ID column, ``mic``, ``zone_mm``, ``method``, ``note``.

    Each row holds an MIC or a zone diameter, never both: an MIC and a zone are
    separate tests. An isolate measured more than once for the drug has one row
    per measurement (identical repeats too), each with a ``note`` such as
    ``2 measurements: 1 MIC, 1 zone``; the note is empty otherwise. A VITEK 2
    trimethoprim-sulfamethoxazole MIC (the two drugs summed) adds ``SUMMED_NOTE``. Rows are
    ordered by ID, MICs (lowest first) before zones (smallest first).

    ``ids`` (``drug_ids.assign``: per drug, ``{isolate_id: drug ID}``) puts
    each isolate's ID for that drug in the ID column, so the files cannot be
    joined; a release always has it. Without it (synthetic data) the ID is the
    ``isolate_id``.

    ``measurements`` (``read_measurements``) supplies every measurement; it must
    cover the same isolates and drugs as ``table`` and ``zones`` and include
    their values. Without it, each isolate's single MIC and zone are used. A
    table without ``isolate_id`` (some synthetic ones) gives files without it.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.csv"):
        old.unlink()
    has_id = ID in table.columns
    if not has_id:
        for d in _drugs(table, None):
            part = table[[d]].dropna().rename(columns={d: "mic"}).assign(zone_mm=pd.NA, method="", note="")
            part[VALUE_COLUMNS].to_csv(out_dir / drug_file(d), index=False)
        return
    if measurements is None:
        measurements = _measurements_from(table, zones)
    else:
        _check_matches(measurements, table, zones)
    m = measurements.copy()
    m["is_zone"] = m.zone_mm.notna()
    m["key"] = [(1, float(z), 0, "") if iz else (0,) + mic_key(v) for v, z, iz in zip(m.mic, m.zone_mm, m.is_zone)]
    for d in _drugs(table, zones):
        part = m[m.drug == d]
        if part.empty:
            continue
        counts = part.groupby(ID).is_zone.agg(n_zone="sum", n="size")
        notes = {i: note(int(r.n - r.n_zone), int(r.n_zone)) for i, r in counts.iterrows()}
        part = part.assign(note=[join_note(notes[i], summed(d, v, meth))
                                 for i, v, meth in zip(part[ID], part.mic, part.method)])
        if ids is None:
            part = part.assign(id=part[ID])
        else:
            part = part.assign(id=part[ID].map(ids[d]))
            if part.id.isna().any():
                raise ValueError(f"{d}: isolates with no ID for the drug")
        part = part.sort_values(["id", "key"]).rename(columns={"id": d})
        part[download_columns(d)].to_csv(out_dir / drug_file(d), index=False)


def method_counts(measurements, drug, kind):
    """[method, measurements] of one drug's MICs (``kind`` "mic") or zones ("zone_mm"), in ``METHODS`` order."""
    m = measurements[(measurements.drug == drug) & measurements[kind].notna() & measurements.method.notna()]
    n = m.method.value_counts()
    return [[k, int(n[k])] for k in METHODS if k in n]


def dist_methods(table, measurements, drug):
    """[MIC label, method, isolates] of one drug: each isolate's MIC (the one the
    distribution counts) by the method of a measurement that gave it, the first
    in ``METHODS`` order where several did. Sums to ``dist``, label by label."""
    if ID not in table.columns or drug not in table:
        return []
    shown = table[[ID, drug]].dropna().rename(columns={drug: "mic"})
    shown["mic"] = shown.mic.astype(str)
    m = measurements[(measurements.drug == drug) & measurements.mic.notna()][[ID, "mic", "method"]].copy()
    m["mic"] = m.mic.astype(str)
    m["method"] = m.method.fillna("Not recorded")
    m["rank"] = m.method.map({k: i for i, k in enumerate(METHODS)})
    first = m.sort_values("rank").drop_duplicates([ID, "mic"])
    j = shown.merge(first, on=[ID, "mic"], how="left")
    j["method"] = j.method.fillna("Not recorded")
    n = j.groupby(["mic", "method"]).size()
    order = {k: i for i, k in enumerate(METHODS)}
    return [[label, method, int(n[(label, method)])]
            for label, method in sorted(n.index, key=lambda t: (mic_key(t[0]), order[t[1]]))]


def summarize(table, zones=None, measurements=None):
    """Per-drug MIC and zone diameter summaries for the Resistance tab.

    With ``measurements`` (``read_measurements``), each drug also gets
    ``methods``: its MIC and zone measurements (not isolates) counted by method,
    and ``distMethods``: its MIC distribution (isolates) split by method.
    """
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
            "file": f"mic/{drug_file(d)}",
            # [MIC label, isolates], lowest to highest; empty when only zones were reported
            "dist": [[label, int(counts[label])] for label in sorted(counts.index, key=mic_key)],
            # Kirby-Bauer: isolates with a zone diameter, and [mm, isolates], smallest first
            "zoneTested": int(len(zone)),
            "zoneDist": [[int(mm), int(zcounts[mm])] for mm in sorted(zcounts.index)],
            # Measurements (every repeat) by method: {"mic": [[method, n]], "zone": [[method, n]]}
            "methods": {"mic": method_counts(measurements, d, "mic"), "zone": method_counts(measurements, d, "zone_mm")}
            if measurements is not None else {"mic": [], "zone": []},
            # [MIC label, method, isolates]: dist split by the method of each isolate's MIC
            "distMethods": dist_methods(table, measurements, d) if measurements is not None and not values.empty else [],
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
