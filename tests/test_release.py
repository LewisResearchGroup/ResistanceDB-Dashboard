from pipeline import release


def summary():
    return {
        "meta": {"years": [2006, 2007], "organisms": [{"name": "Escherichia coli"}], "onsets": ["Community onset"],
                 "sexes": ["Female", "Male"], "ageBands": ["0-17", "18+"], "ageSexGroups": ["0-17"],
                 "cohort": {"raw": 10, "final": 4, "patients": 3}, "synthetic": False},
        # [year, org, onset, sex, age, isolates, deaths, known]
        "cube": [[2006, 0, 0, 0, 0, 2, 1, 2], [2006, 0, 0, 1, 1, 1, 0, 1], [2007, 0, 0, 0, 1, 1, 0, 1]],
        "population": {"2006": 1000}, "season": [[2006, 1, 0, 3]], "treatment": {"byDay": []},
        "ages": [[0, 0, 40, 3]], "ageSexIncidence": [[2006, 0, 0, 0, 1.5]], "ageStandardized": [[2006, 0, 2.0]],
        "resistance": {"isolates": 5, "drugs": []},
    }


def test_only_released_values_are_kept():
    out = release.release(summary())
    # Sex and age emptied, rows merged so counts are not split by them; deaths emptied.
    assert out["cube"] == [[2006, 0, 0, None, None, 3, None, None], [2007, 0, 0, None, None, 1, None, None]]
    assert out["meta"]["cohort"] == {"raw": None, "final": None, "patients": 3}
    assert out["meta"]["sexes"] == [] and out["meta"]["ageBands"] == [] and out["meta"]["ageSexGroups"] == []
    assert out["population"] == {} and out["season"] == [] and out["treatment"] is None
    assert out["ages"] == [] and out["ageSexIncidence"] == [] and out["ageStandardized"] == []
    assert out["resistance"] == {"isolates": 5, "drugs": []}


def test_input_is_left_unchanged():
    s = summary()
    release.release(s)
    assert s == summary()


def test_review_tables_have_labels():
    t = release.tables(release.release(summary()))
    assert t["infections"] == [["year", "organism", "onset", "infections"],
                               [2006, "Escherichia coli", "Community onset", 3],
                               [2007, "Escherichia coli", "Community onset", 1]]
    assert ["patients", 3] in t["totals"]


def write_release(folder, summary_dict, mic_header=("isolate_id", "mic", "zone_mm", "note"), note="", rows=None):
    import csv
    import json
    (folder / "mic").mkdir()
    (folder / "resistancedb.json").write_text(json.dumps(summary_dict))
    with open(folder / "mic" / "amikacin.csv", "w", newline="") as f:
        csv.writer(f).writerows([list(mic_header)] + (rows or [["I000001", "<=2", "", note]]))


def released_with_drug():
    s = release.release(summary())
    s["resistance"]["drugs"] = [{"name": "Amikacin", "abbr": "AMK", "tested": 1, "file": "mic/amikacin.csv",
                                  "dist": [["<=2", 1]]}]
    return s


def test_check_passes_a_clean_release(tmp_path):
    write_release(tmp_path, released_with_drug())
    assert release.problems(tmp_path) == []


def test_check_stops_unreleased_values_files_and_columns(tmp_path):
    s = released_with_drug()
    s["cube"][0][6] = 1  # a 30-day death, not in the release
    write_release(tmp_path, s, mic_header=("isolate_id", "mic", "zone_mm", "note", "organism"))
    (tmp_path / "cohort.csv").write_text("raw\n")
    found = release.problems(tmp_path)
    assert any("outside the release" in p for p in found)
    assert "unexpected file cohort.csv" in found
    assert any(p.startswith("mic/amikacin.csv (Amikacin) has columns") for p in found)


TWO = "2 measurements: 1 MIC, 1 zone"


def test_check_allows_only_a_measurement_count_in_notes(tmp_path):
    write_release(tmp_path, released_with_drug(), rows=[["I000001", "<=2", "", TWO], ["I000001", "", "18", TWO]])
    assert release.problems(tmp_path) == []


def test_check_stops_notes_that_miscount_the_rows(tmp_path):
    # the note says two measurements but the isolate has one row (a repeat lost), and one row lacks its note
    write_release(tmp_path, released_with_drug(),
                  rows=[["I000001", "<=2", "", TWO], ["I000002", "4", "", ""], ["I000002", "", "20", TWO]])
    found = [p for p in release.problems(tmp_path) if "do not count" in p]
    assert found and "I000001" in found[0] and "I000002" in found[0]


def test_check_stops_other_text_in_notes(tmp_path):
    write_release(tmp_path, released_with_drug(), note="E. coli, 2009")
    assert any("notes other than a measurement count" in p for p in release.problems(tmp_path))
