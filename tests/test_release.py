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


def write_release(folder, summary_dict, mic_header=("Amikacin", "mic", "zone_mm", "method", "note"), note="",
                  rows=None, file="Amikacin.csv"):
    import csv
    import json
    (folder / "mic").mkdir()
    (folder / "resistancedb.json").write_text(json.dumps(summary_dict))
    with open(folder / "mic" / file, "w", newline="") as f:
        csv.writer(f).writerows([list(mic_header)] + (rows or [["AMK000001", "<=2", "", "VITEK 2", note]]))


def released_with_drug():
    s = release.release(summary())
    s["resistance"]["drugs"] = [{"name": "Amikacin", "abbr": "AMK", "tested": 1, "file": "mic/Amikacin.csv",
                                  "dist": [["<=2", 1]]}]
    return s


def test_check_passes_a_clean_release(tmp_path):
    write_release(tmp_path, released_with_drug())
    assert release.problems(tmp_path) == []


def test_check_stops_unreleased_values_files_and_columns(tmp_path):
    s = released_with_drug()
    s["cube"][0][6] = 1  # a 30-day death, not in the release
    write_release(tmp_path, s, mic_header=("Amikacin", "mic", "zone_mm", "method", "note", "organism"))
    (tmp_path / "cohort.csv").write_text("raw\n")
    found = release.problems(tmp_path)
    assert any("outside the release" in p for p in found)
    assert "unexpected file cohort.csv" in found
    assert any(p.startswith("mic/Amikacin.csv (Amikacin) has columns") for p in found)


TWO = "2 measurements: 1 MIC, 1 zone"


def test_check_allows_only_a_measurement_count_in_notes(tmp_path):
    write_release(tmp_path, released_with_drug(), rows=[["AMK000001", "<=2", "", "VITEK 2", TWO],
                                                              ["AMK000001", "", "18", "Disk diffusion", TWO]])
    assert release.problems(tmp_path) == []


def test_check_stops_notes_that_miscount_the_rows(tmp_path):
    # the note says two measurements but the isolate has one row (a repeat lost), and one row lacks its note
    write_release(tmp_path, released_with_drug(),
                  rows=[["AMK000001", "<=2", "", "VITEK 2", TWO], ["AMK000002", "4", "", "Etest", ""],
                        ["AMK000002", "", "20", "Disk diffusion", TWO]])
    found = [p for p in release.problems(tmp_path) if "do not count" in p]
    assert found and "AMK000001" in found[0] and "AMK000002" in found[0]


def test_check_stops_other_text_in_notes(tmp_path):
    write_release(tmp_path, released_with_drug(), note="E. coli, 2009")
    assert any("notes other than a measurement count" in p for p in release.problems(tmp_path))


def test_check_stops_methods_not_in_the_list(tmp_path):
    write_release(tmp_path, released_with_drug(), rows=[["AMK000001", "<=2", "", "Sta VI", ""]])
    assert any("methods other than" in p for p in release.problems(tmp_path))
    write_release_again = tmp_path / "b"
    write_release_again.mkdir()
    write_release(write_release_again, released_with_drug(), rows=[["AMK000001", "<=2", "", "", ""]])
    assert any("methods other than" in p for p in release.problems(write_release_again))


def test_review_tables_count_methods():
    s = released_with_drug()
    s["resistance"]["drugs"][0]["methods"] = {"mic": [["VITEK 2", 3], ["Etest", 1]], "zone": [["Disk diffusion", 2]]}
    assert release.tables(s)["methods"] == [["drug", "measure", "method", "measurements"],
                                            ["Amikacin", "MIC", "VITEK 2", 3], ["Amikacin", "MIC", "Etest", 1],
                                            ["Amikacin", "zone", "Disk diffusion", 2]]


def test_check_reports_short_rows_instead_of_crashing(tmp_path):
    write_release(tmp_path, released_with_drug(), rows=[["AMK000001", "2", ""]])
    assert any("without exactly 5 fields" in p for p in release.problems(tmp_path))


SUMMED = "VITEK 2 sum of trimethoprim + sulfamethoxazole"


def sxt_release(tmp_path, rows):
    s = released_with_drug()
    d = s["resistance"]["drugs"][0]
    d["name"], d["file"] = "Trimethoprim-sulfamethoxazole", "mic/Trimethoprim-sulfamethoxazole.csv"
    tmp_path.mkdir()
    write_release(tmp_path, s, rows=rows, file="Trimethoprim-sulfamethoxazole.csv",
                  mic_header=("Trimethoprim-sulfamethoxazole", "mic", "zone_mm", "method", "note"))
    return release.problems(tmp_path)


def test_check_wants_the_summed_note_on_exactly_the_summed_mics(tmp_path):
    ok = [["SXT000001", "<=20", "", "VITEK 2", f"{TWO}; {SUMMED}"], ["SXT000001", "", "18", "Disk diffusion", TWO],
          ["SXT000002", ">=320", "", "VITEK 2", SUMMED], ["SXT000003", "2", "", "Etest", ""],
          ["SXT000004", ">2", "", "VITEK 2", ""]]
    assert sxt_release(tmp_path / "a", ok) == []
    missing = [["SXT000002", ">=320", "", "VITEK 2", ""], ["SXT000003", "2", "", "Etest", SUMMED]]
    found = sxt_release(tmp_path / "b", missing)
    assert any("summed-MIC note on the wrong rows, from line 2 (2 rows)" in p for p in found)
