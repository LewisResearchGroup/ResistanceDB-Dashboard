import pandas as pd
import pytest

from pipeline import constants as C, drug_ids, release, resistance


def crosswalk(tmp_path):
    p = tmp_path / "id_crosswalk.csv"
    pd.DataFrame({"sample": ["s1", "s1b", "s2", "s3"], "genome_id": ["G1", "G2", "G3", "G4"],
                  "isolate": ["a", "a", "b", "c"], "isolate_id": ["I1", "I1", "I2", "I3"]}).to_csv(p, index=False)
    return p


def meas(pairs):
    return pd.DataFrame(pairs, columns=["isolate_id", "drug"])


def test_each_drug_gets_its_own_ids(tmp_path):
    p = crosswalk(tmp_path)
    ids = drug_ids.assign(p, meas([("I1", "Amikacin"), ("I2", "Amikacin"), ("I1", "Ceftriaxone"),
                                   ("I3", "Ceftriaxone")]))
    assert set(ids["Amikacin"]) == {"I1", "I2"} and set(ids["Ceftriaxone"]) == {"I1", "I3"}
    every = list(ids["Amikacin"].values()) + list(ids["Ceftriaxone"].values())
    assert len(set(every)) == 4 and all(drug_ids.PATTERN.fullmatch(i) for i in every)
    assert all(i.startswith("AMK") for i in ids["Amikacin"].values())
    assert all(i.startswith("CRO") for i in ids["Ceftriaxone"].values())
    cw = pd.read_csv(p, dtype=str, keep_default_na=False)
    assert list(cw.columns) == ["sample", "genome_id", "isolate", "isolate_id", "Amikacin", "Ceftriaxone"]
    # Both samples of isolate I1 carry its one ID; I3 was not tested with amikacin.
    assert cw.Amikacin[0] == cw.Amikacin[1] == ids["Amikacin"]["I1"] and cw.Amikacin[3] == ""


def test_drug_codes_are_three_letters_and_never_shared():
    codes = []
    for d in C.DRUGS:
        try:
            codes.append(drug_ids.code(d))
        except ValueError:
            pass  # e.g. 5-Fluorocytosine (5FC): refused until given a code, and not in the data
    assert drug_ids.code("Ceftolozane-tazobactam") == "CZT" and len(codes) == len(set(codes)) > 57


def test_ids_are_kept_across_rebuilds(tmp_path):
    p = crosswalk(tmp_path)
    first = drug_ids.assign(p, meas([("I1", "Amikacin")]))
    again = drug_ids.assign(p, meas([("I1", "Amikacin"), ("I2", "Amikacin")]))
    assert again["Amikacin"]["I1"] == first["Amikacin"]["I1"]
    assert again["Amikacin"]["I2"] != first["Amikacin"]["I1"]


def test_unknown_isolates_are_refused(tmp_path):
    with pytest.raises(ValueError, match="not in"):
        drug_ids.assign(crosswalk(tmp_path), meas([("I9", "Amikacin")]))


def test_downloads_hold_only_the_drug_ids_in_their_order(tmp_path):
    p = crosswalk(tmp_path)
    m = pd.DataFrame({"isolate_id": ["I1", "I2", "I1"], "drug": ["Amikacin", "Amikacin", "Ceftriaxone"],
                      "mic": ["2", "4", "1"], "zone_mm": pd.array([pd.NA] * 3, dtype="Int64"),
                      "method": ["VITEK 2"] * 3})
    table = pd.DataFrame({"isolate_id": ["I1", "I2"], "Amikacin": ["2", "4"], "Ceftriaxone": ["1", None]})
    ids = drug_ids.assign(p, m)
    resistance.drug_files(table, tmp_path / "mic", None, m, ids)
    a = pd.read_csv(tmp_path / "mic" / "Amikacin.csv", dtype=str)
    c = pd.read_csv(tmp_path / "mic" / "Ceftriaxone.csv", dtype=str)
    assert list(a.Amikacin) == sorted(ids["Amikacin"].values()) and list(c.Ceftriaxone) == [ids["Ceftriaxone"]["I1"]]
    assert not set(a.Amikacin) & set(c.Ceftriaxone) and "I1" not in set(a.Amikacin) | set(c.Ceftriaxone)


def test_release_check_refuses_other_drugs_ids_and_isolate_order(tmp_path):
    from tests.test_release import released_with_drug, write_release
    for sub in "ab":
        (tmp_path / sub).mkdir()
    write_release(tmp_path / "a", released_with_drug(), rows=[["I000001", "<=2", "", "VITEK 2", ""],
                                                             ["CRO000002", "<=2", "", "VITEK 2", ""]])
    found = release.problems(tmp_path / "a")
    assert any("not Amikacin IDs" in p and "I000001" in p and "CRO000002" in p for p in found)
    write_release(tmp_path / "b", released_with_drug(), rows=[["AMK000002", "<=2", "", "VITEK 2", ""],
                                                             ["AMK000001", "4", "", "VITEK 2", ""]])
    assert any("not ordered by id" in p for p in release.problems(tmp_path / "b"))

