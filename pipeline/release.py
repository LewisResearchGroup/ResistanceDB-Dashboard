"""What of the real data goes public: the release of the summary.

The site's data are committed to the public repository (``release/``) and
served with it, so only what the visible tabs need is published, as approved:

- infections by year, organism and onset (``cube`` columns 0-2 and 5);
- the labels and totals they need: years, organisms, onsets, patients;
- the MIC and Kirby-Bauer zone diameter summaries and distributions per
  drug, and each drug's download (``mic/*.csv``): one row per measurement
  with isolate_id, the MIC or the zone diameter, and a note counting the
  isolate's measurements where it has more than one.

Everything else keeps its place in the file with no value (``null``, or an
empty list for a whole table), so the file keeps one shape across releases:
a later release fills a column in place by adding it to ``RELEASED_CUBE``,
``RELEASED_COHORT`` or the lists below.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from .resistance import DOWNLOAD_COLUMNS, NOTE_RE, note

# Cube columns: [year, organism, onset, sex, age band, isolates, 30-day deaths,
# isolates with known 30-day outcome]; those in RELEASED_CUBE keep their values.
CUBE_COLUMNS = ["year", "organism", "onset", "sex", "age_band", "isolates", "deaths_30d", "known_outcome_30d"]
RELEASED_CUBE = {"year", "organism", "onset", "isolates"}
# meta.cohort steps (Supplementary Figure S1) released with values.
RELEASED_COHORT = {"patients"}
# meta label lists emptied. The others stay: years, onsets, and the organisms
# with their names and Gram groups (fixed labels from pipeline/constants.py).
EMPTIED_LABELS = ["sexes", "ageBands", "ageSexGroups"]
# Whole tables not in this release: emptied, keeping their type.
EMPTY_TABLES = {"population": {}, "season": [], "treatment": None, "ages": [], "ageSexIncidence": [],
                "ageStandardized": []}


def release(summary: dict) -> dict:
    """The summary with only the released values; everything else empty."""
    out = copy.deepcopy(summary)
    keep = [i for i, c in enumerate(CUBE_COLUMNS) if c in RELEASED_CUBE]
    count = CUBE_COLUMNS.index("isolates")
    # Merge rows that differ only in emptied columns (sex, age band), so no
    # count is split by something the release does not show.
    merged: dict[tuple, int] = defaultdict(int)
    for row in summary["cube"]:
        merged[tuple(row[i] for i in keep if i != count)] += row[count]
    key_cols = [i for i in keep if i != count]
    cube = []
    for key, n in sorted(merged.items()):
        row = [None] * len(CUBE_COLUMNS)
        for i, v in zip(key_cols, key):
            row[i] = v
        row[count] = n
        cube.append(row)
    out["cube"] = cube

    meta = out["meta"]
    meta["cohort"] = {step: (n if step in RELEASED_COHORT else None) for step, n in meta.get("cohort", {}).items()}
    for name in EMPTIED_LABELS:
        meta[name] = []
    out.update(copy.deepcopy(EMPTY_TABLES))
    return out


def tables(summary: dict) -> dict[str, list[list]]:
    """The released tables with readable labels, as written to release/tables/ for review."""
    m = summary["meta"]
    orgs = [o["name"] for o in m["organisms"]]
    infections = [["year", "organism", "onset", "infections"]] + [
        [r[0], orgs[r[1]], m["onsets"][r[2]], r[5]] for r in summary["cube"]]
    res = summary.get("resistance") or {"drugs": []}
    mic_summary = [["drug", "abbreviation", "isolates_with_mic", "lowest_mic", "highest_mic",
                    "isolates_with_zone", "smallest_zone_mm", "largest_zone_mm", "download"]] + [
        [d["name"], d["abbr"], d["tested"], d["dist"][0][0] if d["dist"] else "", d["dist"][-1][0] if d["dist"] else "",
         d.get("zoneTested", 0), d["zoneDist"][0][0] if d.get("zoneDist") else "",
         d["zoneDist"][-1][0] if d.get("zoneDist") else "", d["file"]] for d in res["drugs"]]
    mic_dist = [["drug", "mic", "isolates"]] + [[d["name"], label, n] for d in res["drugs"] for label, n in d["dist"]]
    zone_dist = [["drug", "zone_mm", "isolates"]] + [
        [d["name"], mm, n] for d in res["drugs"] for mm, n in d.get("zoneDist", [])]
    totals = [["item", "value"],
              ["years", f"{m['years'][0]}-{m['years'][1]}"],
              ["organisms", "; ".join(orgs)],
              ["onsets", "; ".join(m["onsets"])],
              ["patients", m["cohort"].get("patients")],
              ["mic_isolates", res.get("isolates")],
              ["mic_median_drugs_per_isolate", res.get("medianTested")],
              ["zone_isolates", res.get("zoneIsolates")],
              ["synthetic", m["synthetic"]]]
    return {"infections": infections, "mic_summary": mic_summary, "mic_distribution": mic_dist,
            "zone_distribution": zone_dist, "totals": totals}


def problems(folder: Path) -> list[str]:
    """What in a release folder is not as released: anything here stops the deploy.

    The summary must hold only the released values (``release`` changes
    nothing), and the folder only the summary, one download per drug with
    exactly isolate_id, MIC, zone diameter and note (only the measurement
    count, ``resistance.NOTE_RE``, and the right count for the isolate's
    rows), and the review tables.
    """
    out = []
    summary = json.loads((folder / "resistancedb.json").read_text())
    if release(summary) != summary:
        out.append("resistancedb.json holds values outside the release (pipeline/release.py)")
    drugs = {d["file"]: d["name"] for d in (summary.get("resistance") or {}).get("drugs", [])}
    allowed = {"resistancedb.json"} | set(drugs) | {f"tables/{name}.csv" for name in tables(summary)}
    files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    out += [f"unexpected file {f}" for f in sorted(files - allowed)]
    out += [f"missing file {f}" for f in sorted(set(drugs) - files)]
    for file, name in sorted(drugs.items()):
        if file in files:
            with open(folder / file, newline="") as f:
                rows = csv.reader(f)
                header = next(rows, [])
                body = [r for r in rows if r]
            notes = {r[-1] for r in body if r[-1]}
            if header != DOWNLOAD_COLUMNS:
                out.append(f"{file} ({name}) has columns {header}, not {DOWNLOAD_COLUMNS}")
            elif any(not NOTE_RE.fullmatch(n) for n in notes):
                bad = sorted(n for n in notes if not NOTE_RE.fullmatch(n))[:3]
                out.append(f"{file} ({name}) has notes other than a measurement count: {bad}")
            else:
                wrong = _miscounted(body)
                if wrong:
                    out.append(f"{file} ({name}) has notes that do not count the isolate's rows: {wrong[:3]}")
    return out


def _miscounted(rows):
    """Isolates whose rows' notes are not the count of their MIC and zone rows (``resistance.note``)."""
    counts = defaultdict(lambda: [0, 0])
    for isolate, mic, zone, _ in rows:
        counts[isolate][0] += bool(mic)
        counts[isolate][1] += bool(zone)
    return sorted({isolate for isolate, _, _, n in rows if n != note(*counts[isolate])})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a release folder holds only released data.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path("release"))
    found = problems(parser.parse_args(argv).folder)
    for problem in found:
        print(problem, file=sys.stderr)
    print("release ok" if not found else f"{len(found)} problem(s) in the release")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
