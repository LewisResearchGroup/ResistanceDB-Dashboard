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
        # C: not an index isolate; D: companion; E: not a study pathogen.
        ("C", "Escherichia coli", "Ceftriaxone", "<=1", "S"),
        ("D", "Escherichia coli", "Ceftriaxone", "<=1", "S"),
        ("E", "Staphylococcus lugdunensis", "Vancomycin", "1", "S"),
    ]
    ast = pd.DataFrame(rows, columns=["isolate_id", "ORG_LONG_NAME", "ANTIBIOTIC", "MIC", "INTERP"])
    return ast, isolates


def test_selects_index_isolates_of_study_pathogens(export):
    ast, isolates = export
    assert apl_mic.select_isolates(isolates, ast) == {"A", "B"}


def test_table_has_id_and_mics_only(export):
    table = apl_mic.build(*export, seed=0)
    assert set(table.columns) == {"isolate_id", "Ceftriaxone", "Amoxicillin-clavulanate", "Vancomycin",
                                  "Quinupristin-dalfopristin"}
    assert set(table.isolate_id) == {"A", "B"}
    assert len(table) == 2
    cro = sorted(table.Ceftriaxone.dropna())
    assert cro == ["4"]  # the higher of two MICs; no S/I/R anywhere
    assert table.set_index("isolate_id").loc["A", "Ceftriaxone"] == "4"
    assert sorted(table.Vancomycin.dropna()) == ["<=1"]  # V prefix removed
    assert sorted(table["Quinupristin-dalfopristin"].dropna()) == ["0.5"]
    resistance.validate(table)  # passes the MIC table's own checks
