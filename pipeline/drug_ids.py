"""A separate random ID for each isolate in each drug's download, so the downloads cannot be joined.

The published files must not let anyone put an isolate's results for two drugs
back together, or link them to the genomics data. So no published file holds
``isolate_id`` (the key of the de-identified export and of the genomes).
Instead, each (isolate, drug) pair gets its own ID:

- the drug's three-letter code (``code``: ``AMK``, ``CRO``) and six random
  digits, ``AMK048213``: the code makes it unique across drugs;
- the digits drawn with ``secrets`` (the operating system's random source):
  no seed, and nothing derived from the isolate or any other ID, so one
  drug's ID says nothing about another's.

Each drug's file is ordered by these IDs (``resistance.drug_files``), so the
row order is random too and does not line up across files.

The only record of which ID belongs to which isolate is the private crosswalk
(``--drug-ids``, ``APL_Genomics/private/id_crosswalk.csv``): one column per
drug, named as the drug is (``Amikacin``, ``Ceftriaxone``: the source table's
``ANTIBIOTIC`` names, after ``apl_mic.ANTIBIOTIC_NAMES``), beside its
``sample``, ``genome_id``, ``isolate`` and ``isolate_id``. IDs already there
are kept, so a rebuild publishes the same IDs; only new (isolate, drug) pairs
get new ones. The crosswalk's own columns and rows are never changed.
"""

import os
import re
import secrets
from pathlib import Path

import pandas as pd

from . import constants as C
from .resistance import ID

DIGITS = 6
PATTERN = re.compile(rf"[A-Z]{{3}}\d{{{DIGITS}}}")
CROSSWALK_COLUMNS = ("sample", "genome_id", "isolate", "isolate_id")
# Codes for the IDs where the site's abbreviation is not three letters
# (WHONET's code for ceftolozane-tazobactam).
ID_CODES = {"Ceftolozane-tazobactam": "CZT"}
# Stop well before a drug runs out of six-digit IDs, so drawing stays quick.
MAX_PER_DRUG = 10 ** DIGITS // 2


def code(drug):
    """The three-letter code that starts ``drug``'s IDs."""
    c = ID_CODES.get(drug, C.DRUG_ABBR.get(drug, ""))
    if not re.fullmatch(r"[A-Z]{3}", c):
        raise ValueError(f"{drug} has no three-letter code for its IDs: add one to drug_ids.ID_CODES")
    return c


def _check_codes():
    codes = {}
    for d in C.DRUGS:
        try:
            c = code(d)
        except ValueError:
            continue  # a drug not in the data needs none until it is
        if c in codes:
            raise ValueError(f"{d} and {codes[c]} share the ID code {c}")
        codes[c] = d


def _new_ids(drug, n, taken):
    if len(taken) + n > MAX_PER_DRUG:
        raise ValueError(f"{drug}: more than {MAX_PER_DRUG} IDs; use more digits")
    out = []
    while len(out) < n:
        i = f"{code(drug)}{secrets.randbelow(10 ** DIGITS):0{DIGITS}d}"
        if i not in taken:
            taken.add(i)
            out.append(i)
    return out


def assign(crosswalk_path, measurements):
    """Each drug's ``{isolate_id: drug ID}``, adding new pairs' IDs to the crosswalk.

    ``measurements`` holds ``isolate_id`` and ``drug``. Every ``isolate_id``
    must be in the crosswalk. The crosswalk is rewritten only if IDs were added.
    """
    _check_codes()
    path = Path(crosswalk_path)
    cw = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing_cols = [c for c in CROSSWALK_COLUMNS if c not in cw.columns]
    if missing_cols:
        raise ValueError(f"{path} lacks the columns {missing_cols}")
    unknown = sorted(set(measurements[ID]) - set(cw[ID]))
    if unknown:
        raise ValueError(f"{len(unknown)} isolate_ids are not in {path}, e.g. {unknown[:3]}")
    for d in [c for c in cw.columns if c not in CROSSWALK_COLUMNS]:
        if d not in C.DRUGS:
            raise ValueError(f"{path} has a column {d!r} that is neither its own nor a drug")
        vals = cw[d][cw[d] != ""]
        bad = vals[~vals.str.fullmatch(rf"{code(d)}\d{{{DIGITS}}}")]
        if len(bad):
            raise ValueError(f"{path} column {d} holds values that are not {d} IDs: {list(bad[:3])}")
        # One isolate can have several rows (samples); they share its ID.
        per_isolate = cw.loc[cw[d] != "", [ID, d]].drop_duplicates()
        if per_isolate[ID].duplicated().any() or per_isolate[d].duplicated().any():
            raise ValueError(f"{path} column {d} does not give each isolate exactly one ID of its own")

    changed = False
    out = {}
    for d in sorted(set(measurements.drug)):
        if d not in cw.columns:
            cw[d] = ""
        have = cw.loc[cw[d] != "", [ID, d]].drop_duplicates().set_index(ID)[d].to_dict()
        need = sorted(set(measurements.loc[measurements.drug == d, ID]) - set(have))
        if need:
            # Shuffle before handing out, so the order of isolate_ids leaves no trace.
            secrets.SystemRandom().shuffle(need)
            have.update(zip(need, _new_ids(d, len(need), set(have.values()))))
            cw[d] = cw[ID].map(have).fillna("")
            changed = True
        out[d] = have
    if changed:
        _write(cw, path)
    return out


def _write(cw, path):
    """Write atomically, keeping the file's permissions."""
    tmp = path.with_name(path.name + ".tmp")
    cw.to_csv(tmp, index=False)
    os.chmod(tmp, path.stat().st_mode & 0o777)
    os.replace(tmp, path)
