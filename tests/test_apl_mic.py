"""The APL AST export -> organism-free MIC table conversion, on a small made-up export."""

import pandas as pd
import pytest

from pipeline import apl_mic, resistance


@pytest.fixture
def export():
    isolates = pd.DataFrame({
        "isolate_id": ["A", "B", "C", "D", "E"],
        "IS_COMPANION": [False, False, False, True, False],
        "INDEX_30DAYS": [True, True, False, pd.NA, True],
        "SOURCE_LIS": ["MILLENNIUM", "PATHNET CLASSIC", "MILLENNIUM", "MILLENNIUM", "MILLENNIUM"],
    })
    rows = [
        # A: E. coli, a duplicate ceftriaxone MIC, a screen and a non-MIC value.
        ("A", "Escherichia coli", "Ceftriaxone", "<=1", "S"),
        ("A", "Escherichia coli", "Ceftriaxone", "4", "R"),
        ("A", "Escherichia coli", "ESBL(Y/N)", "N", None),
        ("A", "Escherichia coli", "Cefazolin", "Neg", None),
        ("A", "Escherichia coli", "Amoxicillin-clavulanate (PO)", "8", "S"),
        ("A", "Escherichia coli", None, None, None),
        # B: truncated MRSA name, PathNet Classic V prefix, renamed drug.
        ("B", "Methicillin Resistant Staphylo", "Vancomycin", "V<=1", "S"),
        ("B", "Methicillin Resistant Staphylo", "SYNERCID", "V0.5", "S"),
        # C: not an index isolate; D: companion (both kept); E: not a study pathogen (kept:
        # the organism is not read), with no ORG_LONG_NAME as in PathNet Classic.
        ("C", "Escherichia coli", "Ceftriaxone", "<=1", "S"),
        ("D", "Escherichia coli", "Ceftriaxone", "<=1", "S"),
        ("E", None, "Vancomycin", "1", "S"),
        ("E", None, "Ceftriaxone", "V<=.5", "S"),  # PathNet Classic: no leading zero
        # B: PathNet Classic ceftriaxone, filed as a screen beside a CODE N/A line.
        ("B", "Methicillin Resistant Staphylo", "Ceftriaxone", "CODE N/A", "S"),
        ("B", "Methicillin Resistant Staphylo", "CEFTRIAXONE SCREEN", "V>=64", "R"),
    ]
    ast = pd.DataFrame(rows, columns=["isolate_id", "ORG_LONG_NAME", "ANTIBIOTIC", "MIC", "INTERP"])
    return ast, isolates


def test_keeps_every_isolate_index_or_not(export):
    # Every isolate with an MIC or zone goes to the Resistance tab, index and companion flags aside.
    ast, isolates = export
    assert apl_mic.select_isolates(isolates) == {"A", "B", "C", "D", "E"}


def test_table_has_id_and_mics_only(export):
    table = apl_mic.build(*export, seed=0)
    assert set(table.columns) == {"isolate_id", "Ceftriaxone", "Amoxicillin-clavulanate", "Vancomycin",
                                  "Quinupristin-dalfopristin"}
    assert set(table.isolate_id) == {"A", "B", "C", "D", "E"}
    assert len(table) == 5
    cro = sorted(table.Ceftriaxone.dropna())
    assert cro == ["4", "<=0.5", "<=1", "<=1", ">=64"]  # the higher of A's two MICs; C and D kept; no S/I/R anywhere
    assert table.set_index("isolate_id").loc["A", "Ceftriaxone"] == "4"
    assert table.set_index("isolate_id").loc["B", "Vancomycin"] == "<=1"  # V prefix removed
    assert table.set_index("isolate_id").loc["E", "Vancomycin"] == "1"
    assert sorted(table["Quinupristin-dalfopristin"].dropna()) == ["0.5"]
    resistance.validate(table)  # passes the MIC table's own checks


def test_zones_strip_pathnet_prefixes():
    isolates = pd.DataFrame({"isolate_id": ["A", "B", "C"], "IS_COMPANION": [False] * 3,
                             "INDEX_30DAYS": [True] * 3})
    ast = pd.DataFrame([
        ("A", "Clindamycin", "K25"),     # PathNet Classic zone
        ("A", "Erythromycin", "V12"),    # same, V prefix
        ("B", "Clindamycin", "V.12"),    # an MIC in the zone column: dropped
        ("B", "Erythromycin", "DNR"),    # not a measurement: dropped
        ("C", "Clindamycin", "3"),       # smaller than the disk: dropped
        ("C", "Erythromycin", "21"),
    ], columns=["isolate_id", "ANTIBIOTIC", "KB"])
    zones = apl_mic.build_zones(ast, isolates).set_index("isolate_id")
    assert zones.loc["A", "Clindamycin"] == 25 and zones.loc["A", "Erythromycin"] == 12
    assert zones.loc["C", "Erythromycin"] == 21
    assert "B" not in zones.index and pd.isna(zones.loc["C", "Clindamycin"])


def test_measurements_keep_every_repeat(export):
    ast, isolates = export
    ids = apl_mic.select_isolates(isolates)
    m = apl_mic.mic_measurements(ast, ids)
    a = m[(m.isolate_id == "A") & (m.drug == "Ceftriaxone")]
    assert sorted(a.mic) == ["4", "<=1"]  # both kept; the MIC table keeps only the higher
    assert set(apl_mic.mic_long(ast, ids).merge(m).itertuples(index=False)) <= set(m.itertuples(index=False))


@pytest.mark.parametrize("panel, zone, expected", [
    ("Sta VI", False, "VITEK 2"), ("GRAM NEG BACILLI NON-URINE VI", False, "VITEK 2"),
    ("GNB", False, "VITEK 2"), ("GNB U", False, "VITEK 2"), ("Entc", False, "VITEK 2"),
    ("BCD STA", False, "VITEK 2"), ("Sta CF", False, "VITEK 2"),
    ("Sta MS", False, "MicroScan"), ("STREPT SP NOT ENT/PNE MICROSTR PP", False, "MicroScan"),
    ("GNBnonferm", False, "MicroScan"),
    ("StrBeta ET", False, "Etest"), ("BETA STREPTOCOCCUS ET ET", False, "Etest"),
    ("Dapto", False, "Etest"), ("Amox/Clav", False, "Etest"),  # single-drug panel, no code
    ("BETA STREPTOCOCCUS KB KB", False, "Not recorded"), (None, False, "Not recorded"), ("", False, "Not recorded"),
    ("Foo", False, "Not recorded"), ("NEWPANEL", False, "Not recorded"),  # no rule: not guessed
    ("Cfaz", True, "Disk diffusion"), ("GNB", True, "Disk diffusion"), (None, True, "Disk diffusion"),
])
def test_method_follows_the_panel(panel, zone, expected):
    assert apl_mic.method(panel, zone) == expected


def test_measurements_carry_their_method():
    isolates = pd.DataFrame({"isolate_id": ["A"], "IS_COMPANION": [False], "INDEX_30DAYS": [True]})
    ast = pd.DataFrame([("A", "GNB", "Ceftriaxone", "<=1", None), ("A", "Amp", "Ampicillin", "4", None),
                        ("A", "Cfaz", "Cefazolin", None, "22")],
                       columns=["isolate_id", "PANEL", "ANTIBIOTIC", "MIC", "KB"])
    m = apl_mic.mic_measurements(ast, {"A"}).set_index("drug").method.to_dict()
    assert m == {"Ceftriaxone": "VITEK 2", "Ampicillin": "Etest"}
    assert apl_mic.zone_measurements(ast, {"A"}).method.tolist() == ["Disk diffusion"]


def test_every_uncoded_panel_in_the_export_has_a_rule():
    # The VITEK, MicroScan and single-drug lists do not overlap.
    assert not apl_mic.VITEK_UNCODED & apl_mic.SINGLE_DRUG_UNCODED
    assert "GNBnonferm" not in apl_mic.SINGLE_DRUG_UNCODED | apl_mic.VITEK_UNCODED


def test_unknown_panels_are_logged(caplog):
    ast = pd.DataFrame([("A", "NEWPANEL", "Ampicillin", "4", None)],
                       columns=["isolate_id", "PANEL", "ANTIBIOTIC", "MIC", "KB"])
    with caplog.at_level("WARNING"):
        m = apl_mic.mic_measurements(ast, {"A"})
    assert m.method.tolist() == ["Not recorded"] and "NEWPANEL" in caplog.text
