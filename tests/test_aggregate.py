import json

import pandas as pd
import pytest

from pipeline import aggregate, constants as C, resistance
from pipeline.cohort import build_cohort, index_isolates
from pipeline.mock_data import make_cohort, make_mic_table, make_population, minimal_extract


@pytest.fixture(scope="module")
def raw():
    return make_cohort(seed=1)


@pytest.fixture(scope="module")
def kept(raw):
    """The rows the summary is built from: the cohort, minus the last 30 days' outcomes."""
    return build_cohort(raw)[0]


@pytest.fixture(scope="module")
def mic(raw):
    return make_mic_table(raw, seed=1)


@pytest.fixture(scope="module")
def summary(raw, mic):
    return aggregate.build(raw, make_population(), mic=mic)


def test_cube_counts_every_cohort_row(kept, summary):
    assert sum(r[5] for r in summary["cube"]) == len(kept)
    assert sum(r[3] for r in summary["season"]) == len(kept)


def test_mortality_counts_match_source(kept, summary):
    col = kept[C.MORTALITY_COL]
    assert sum(r[7] for r in summary["cube"]) == col.notna().sum()
    assert sum(r[6] for r in summary["cube"]) == (col == True).sum()  # noqa: E712


def test_marks_synthetic_data(raw, summary):
    assert summary["meta"]["synthetic"] is True
    real = aggregate.build(raw.drop(columns="SYNTHETIC"), make_population())
    assert real["meta"]["synthetic"] is False


def test_output_has_no_row_level_identifiers(summary):
    text = json.dumps(summary)
    assert "PBLC_NBR" not in text and "COLLECT_DTM" not in text and C.PATIENT_COL not in text


def test_population_must_cover_years(raw):
    pop = make_population()
    with pytest.raises(ValueError, match="population"):
        aggregate.build(raw, pop[pd.to_datetime(pop.DATE).dt.year >= 2010])


def test_unknown_onset_and_sex_are_kept(raw, kept):
    df = raw.astype({C.ACQUISITION_COL: object, "GENDER": object})
    ids = kept.index[:5]
    df.loc[ids, C.ACQUISITION_COL] = None
    df.loc[ids[:3], "GENDER"] = None
    s = aggregate.build(df, make_population())
    assert "Unknown" in s["meta"]["onsets"] and "Unknown" in s["meta"]["sexes"]
    assert sum(r[5] for r in s["cube"]) == len(kept)


def test_falls_back_to_hospital_onset_flag(raw):
    s = aggregate.build(raw.drop(columns=C.ACQUISITION_COL), make_population())
    assert s["meta"]["onsets"] == [C.ACQUISITIONS[0], C.ACQUISITIONS[2]]


def test_cohort_needs_patient_and_linkage_columns(raw):
    with pytest.raises(ValueError, match=C.PATIENT_COL):
        build_cohort(raw.drop(columns=C.PATIENT_COL))


def test_index_isolates_anchor_on_the_last_index():
    t = pd.to_datetime(["2010-01-01", "2010-01-20", "2010-02-05", "2010-02-10", "2010-03-20"])
    df = pd.DataFrame({C.PATIENT_COL: 1, "ORGANISM": "Escherichia coli", "COLLECT_DTM": t})
    # Jan 1 index; Jan 20 within 30 days; Feb 5 is 35 days after Jan 1, so a new
    # index; Feb 10 within its window; Mar 20 is 43 days after Feb 5.
    assert index_isolates(df).tolist() == [True, False, True, False, True]


def test_export_tables_are_labelled(summary, tmp_path):
    tables = aggregate.export_tables(summary)
    assert set(tables) >= {"cohort_flow", "population", "cube", "mic_summary", "mic_distribution"}
    assert tables["cube"].isolates.sum() == sum(r[5] for r in summary["cube"])
    tested = sum(d["tested"] for d in summary["resistance"]["drugs"])
    assert tables["mic_distribution"].isolates.sum() == tested
    for df in tables.values():
        df.to_parquet(tmp_path / "t.parquet")


def test_age_standardized_accepts_full_names(tmp_path):
    fn = tmp_path / "std.csv"
    pd.DataFrame({"YEAR": [2010, 2011], "Escherichia coli": [70.0, 71.5], "GAS": [6.4, 6.8]}).to_csv(fn, index=False)
    table = aggregate.read_age_standardized(fn)
    assert list(table.columns) == ["E. coli", "GAS"]
    assert aggregate.age_standardized_rows(table, 2011, 2022) == [[2011, 0, 71.5], [2011, 5, 6.8]]


def test_age_standardized_rejects_unknown_organisms(tmp_path):
    fn = tmp_path / "std.csv"
    pd.DataFrame({"YEAR": [2010], "Coagulase negative Staphylococcus": [9.0]}).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="not study pathogens"):
        aggregate.read_age_standardized(fn)


def test_minimal_extract_builds_overview(raw, kept, summary):
    """The minimum cohort extract (no age, sex, month, mortality or drugs) gives the same counts."""
    small = minimal_extract(raw)
    assert set(small.columns) & ({"GENDER", "NAGE_YR", "MONTH", C.MORTALITY_COL} | set(C.DRUGS)) == set()
    s = aggregate.build(small, make_population())
    assert sum(r[5] for r in s["cube"]) == len(kept)
    assert s["meta"]["sexes"] == ["Unknown"] and s["meta"]["ageBands"][-1] == "Unknown"
    assert sum(r[7] for r in s["cube"]) == 0
    assert s["season"] == [] and s["ages"] == []
    assert s["meta"]["cohort"] == summary["meta"]["cohort"]


def test_cohort_drug_columns_never_reach_the_summary(raw):
    """Drug results in the cohort extract are ignored: resistance only comes from the MIC table."""
    s = aggregate.build(raw, make_population())
    assert s["resistance"] is None
    assert "Ceftriaxone" not in json.dumps(s)


def test_mic_table_has_only_drug_mics(kept, mic):
    assert set(mic.columns) <= set(C.DRUGS) | {resistance.ID, resistance.SYNTHETIC}
    assert len(mic) == len(kept)  # one row per cohort isolate tested against anything
    values = set(mic.drop(columns=[resistance.ID, resistance.SYNTHETIC]).stack().dropna())
    assert not values & {"S", "I", "R"}
    assert all(resistance._MIC_RE.match(v) for v in values)


@pytest.mark.parametrize("column", ["ORGANISM", "PATHOGEN", C.PATIENT_COL, "COLLECT_DTM", "YEAR", "PBLC_NBR"])
def test_mic_table_refuses_columns_that_could_link(mic, column):
    with pytest.raises(ValueError, match="no organism, patient or date"):
        resistance.clean(mic.assign(**{column: "x"}))


def test_mic_table_refuses_interpretations(mic):
    bad = mic.copy()
    bad.loc[0, "Ceftriaxone"] = "R"
    with pytest.raises(ValueError, match="no S/I/R"):
        resistance.clean(bad)


def test_mic_rows_are_shuffled(mic):
    """Row order cannot be matched with the cohort's: cleaning again with another seed reorders the rows."""
    again = resistance.clean(mic, seed=99)
    assert sorted(map(tuple, again.fillna("").to_numpy())) == sorted(map(tuple, mic.fillna("").to_numpy()))
    assert not again.fillna("").equals(mic.fillna(""))


def test_mic_summary_matches_table(mic, summary):
    drugs = {d["name"]: d for d in summary["resistance"]["drugs"]}
    cro = mic["Ceftriaxone"].dropna()
    d = drugs["Ceftriaxone"]
    assert d["tested"] == len(cro) == sum(n for _label, n in d["dist"])
    labels = [label for label, _n in d["dist"]]
    assert labels == sorted(labels, key=resistance.mic_key)
    assert summary["resistance"]["isolates"] == len(mic)
    text = json.dumps(summary["resistance"])
    assert not any(o[1] in text for o in C.PATHOGENS)


def test_mic_order():
    assert sorted([">4", "2", "<=0.5", "4", "1"], key=resistance.mic_key) == ["<=0.5", "1", "2", "4", ">4"]
    # Same value, different qualifier: one order whatever the input order.
    labels = [">16", ">=16", "16", "<=16", "<16", "=16"]
    want = ["<16", "<=16", "16", "=16", ">=16", ">16"]
    assert sorted(labels, key=resistance.mic_key) == want
    assert sorted(reversed(labels), key=resistance.mic_key) == want


def test_mic_ids_must_be_unique(mic):
    bad = mic.copy()
    bad.loc[1, resistance.ID] = bad.loc[0, resistance.ID]
    with pytest.raises(ValueError, match="repeats"):
        resistance.clean(bad)


def test_drug_files_hold_id_and_mic(mic, summary, tmp_path):
    resistance.drug_files(mic, tmp_path)
    d = next(d for d in summary["resistance"]["drugs"] if d["name"] == "Ceftriaxone")
    f = pd.read_csv(tmp_path / d["file"].removeprefix("mic/"), dtype=str)
    assert d["file"] == "mic/Ceftriaxone.csv"
    assert list(f.columns) == resistance.download_columns("Ceftriaxone")
    assert len(f) == d["tested"] and f.Ceftriaxone.is_unique and f.zone_mm.isna().all()
    assert f.note.isna().all()  # one measurement each: no note
    assert len(list(tmp_path.glob("*.csv"))) == len(summary["resistance"]["drugs"])


def zone_table(tmp_path, rows):
    fn = tmp_path / "zones.csv"
    pd.DataFrame(rows).to_csv(fn, index=False)
    return resistance.read_zone_table(fn)


def test_zones_join_the_mic_downloads_and_summaries(tmp_path):
    mic = resistance.clean(pd.DataFrame({resistance.ID: ["I1", "I2"], "Cefazolin": ["<=4", "16"]}))
    zones = zone_table(tmp_path, {resistance.ID: ["I2", "I3"], "Cefazolin": [6, 24], "Fosfomycin": [20, None]})
    summary = resistance.summarize(mic, zones)
    cfz = next(d for d in summary["drugs"] if d["name"] == "Cefazolin")
    assert cfz["tested"] == 2 and cfz["zoneTested"] == 2 and cfz["zoneDist"] == [[6, 1], [24, 1]]
    # A drug with zones only is listed, with no MICs.
    fof = next(d for d in summary["drugs"] if d["name"] == "Fosfomycin")
    assert fof["tested"] == 0 and fof["dist"] == [] and fof["zoneDist"] == [[20, 1]]
    assert summary["zoneIsolates"] == 2
    out = tmp_path / "mic"
    resistance.drug_files(mic, out, zones)
    f = pd.read_csv(out / "Cefazolin.csv", dtype=str).fillna("")
    # An MIC and a zone are separate tests: one row each, with a note on both.
    two = "2 measurements: 1 MIC, 1 zone"
    # Without a measurement table there is no method.
    assert f.values.tolist() == [["I1", "<=4", "", "", ""], ["I2", "16", "", "", two], ["I2", "", "6", "", two],
                                 ["I3", "", "24", "", ""]]
    assert pd.read_csv(out / "Fosfomycin.csv", dtype=str).fillna("").values.tolist() == [["I2", "", "20", "", ""]]


def test_downloads_keep_every_measurement(tmp_path):
    mic = resistance.clean(pd.DataFrame({resistance.ID: ["I1", "I2"], "Ampicillin": ["<=2", "4"]}))
    zones = zone_table(tmp_path, {resistance.ID: ["I2"], "Ampicillin": [12]})
    m = pd.DataFrame([("I1", "Ampicillin", "1.5", None, "Etest"), ("I1", "Ampicillin", "<=2", None, "VITEK 2"),
                      ("I2", "Ampicillin", "4", None, "VITEK 2"),
                      ("I2", "Ampicillin", "4", None, "VITEK 2"),  # identical repeat
                      ("I2", "Ampicillin", None, "12", "Disk diffusion"),
                      ("I2", "Ampicillin", None, "14", "Disk diffusion")],
                     columns=list(resistance.MEASUREMENT_COLUMNS))
    fn = tmp_path / "m.csv"
    m.to_csv(fn, index=False)
    out = tmp_path / "mic"
    resistance.drug_files(mic, out, zones, resistance.read_measurements(fn))
    f = pd.read_csv(out / "Ampicillin.csv", dtype=str).fillna("")
    a, b = "2 measurements: 2 MICs", "4 measurements: 2 MICs, 2 zones"
    assert f.values.tolist() == [["I1", "1.5", "", "Etest", a], ["I1", "<=2", "", "VITEK 2", a],
                                 ["I2", "4", "", "VITEK 2", b], ["I2", "4", "", "VITEK 2", b],
                                 ["I2", "", "12", "Disk diffusion", b], ["I2", "", "14", "Disk diffusion", b]]
    assert all(resistance.NOTE_RE.fullmatch(n) for n in f.note if n)
    # The summary counts measurements, repeats included, by method.
    amp = next(d for d in resistance.summarize(mic, zones, resistance.read_measurements(fn))["drugs"]
               if d["name"] == "Ampicillin")
    assert amp["methods"] == {"mic": [["VITEK 2", 3], ["Etest", 1]], "zone": [["Disk diffusion", 2]]}
    # The chart's isolates by the method of the MIC it shows for them.
    assert amp["distMethods"] == [["<=2", "VITEK 2", 1], ["4", "VITEK 2", 1]]


def test_distribution_by_method_sums_to_the_distribution(tmp_path):
    d = "Penicillin"
    mic = resistance.clean(pd.DataFrame({resistance.ID: ["I1", "I2", "I3", "I4"], d: ["0.5", "0.5", "2", "0.02"]}))
    m = pd.DataFrame([("I1", d, "0.5", None, "Etest"), ("I1", d, "0.5", None, "VITEK 2"),  # a tie: VITEK 2 first
                      ("I2", d, "0.5", None, "Etest"), ("I3", d, "2", None, "MicroScan"),
                      ("I4", d, "0.02", None, "Not recorded")],
                     columns=list(resistance.MEASUREMENT_COLUMNS))
    fn = tmp_path / "m.csv"
    m.to_csv(fn, index=False)
    pen = resistance.summarize(mic, None, resistance.read_measurements(fn))["drugs"][0]
    assert pen["distMethods"] == [["0.02", "Not recorded", 1], ["0.5", "VITEK 2", 1], ["0.5", "Etest", 1],
                                  ["2", "MicroScan", 1]]
    totals = {}
    for label, _, n in pen["distMethods"]:
        totals[label] = totals.get(label, 0) + n
    assert totals == dict(pen["dist"])


def test_downloads_note_vitek_summed_trimethoprim_sulfamethoxazole(tmp_path):
    d = "Trimethoprim-sulfamethoxazole"
    mic = resistance.clean(pd.DataFrame({resistance.ID: ["I1", "I2", "I3"], d: ["<=20", ">=320", "2"]}))
    m = pd.DataFrame([("I1", d, "<=20", None, "VITEK 2"), ("I1", d, "1", None, "Etest"),
                      ("I2", d, ">=320", None, "VITEK 2"), ("I3", d, "2", None, "Etest")],
                     columns=list(resistance.MEASUREMENT_COLUMNS))
    fn = tmp_path / "m.csv"
    m.to_csv(fn, index=False)
    out = tmp_path / "mic"
    resistance.drug_files(mic, out, None, resistance.read_measurements(fn))
    f = pd.read_csv(out / "Trimethoprim-sulfamethoxazole.csv", dtype=str).fillna("")
    two, s = "2 measurements: 2 MICs", resistance.SUMMED_NOTE
    assert f.note.tolist() == [two, f"{two}; {s}", s, ""]
    assert all(resistance.NOTE_RE.fullmatch(n) for n in f.note if n)
    assert [resistance.split_note(n) for n in f.note] == [(two, False), (two, True), ("", True), ("", False)]


def test_measurements_must_match_the_single_values(tmp_path):
    mic = resistance.clean(pd.DataFrame({resistance.ID: ["I1"], "Ampicillin": ["<=2"]}))
    fn = tmp_path / "m.csv"
    pd.DataFrame([("I1", "Ampicillin", "4", None, "VITEK 2")],
                 columns=list(resistance.MEASUREMENT_COLUMNS)).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="not among"):
        resistance.drug_files(mic, tmp_path / "mic", None, resistance.read_measurements(fn))
    pd.DataFrame([("I1", "Ampicillin", "<=2", None, "VITEK 2"), ("I9", "Ampicillin", "1", None, "VITEK 2")],
                 columns=list(resistance.MEASUREMENT_COLUMNS)).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="different isolates"):
        resistance.drug_files(mic, tmp_path / "mic", None, resistance.read_measurements(fn))


def test_measurement_table_refuses_other_columns_and_values(tmp_path):
    fn = tmp_path / "m.csv"
    pd.DataFrame({"isolate_id": ["I1"], "drug": ["Ampicillin"], "mic": ["2"], "zone_mm": [None],
                  "method": ["VITEK 2"], "organism": ["E. coli"]}).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="exactly the columns"):
        resistance.read_measurements(fn)
    pd.DataFrame([("I1", "Ampicillin", "S", None, "VITEK 2")],
                 columns=list(resistance.MEASUREMENT_COLUMNS)).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="not MICs"):
        resistance.read_measurements(fn)
    pd.DataFrame([("I1", "Ampicillin", "2", "20", "VITEK 2")],
                 columns=list(resistance.MEASUREMENT_COLUMNS)).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="exactly one"):
        resistance.read_measurements(fn)
    pd.DataFrame([("I1", "Ampicillin", "2", None, "Sta VI")],
                 columns=list(resistance.MEASUREMENT_COLUMNS)).to_csv(fn, index=False)
    with pytest.raises(ValueError, match="methods not in"):
        resistance.read_measurements(fn)


def test_zone_table_refuses_what_is_not_a_diameter(tmp_path):
    with pytest.raises(ValueError, match="whole mm"):
        zone_table(tmp_path, {resistance.ID: ["I1"], "Cefazolin": ["S"]})
    with pytest.raises(ValueError, match="whole mm"):
        zone_table(tmp_path, {resistance.ID: ["I1"], "Cefazolin": [3]})
    with pytest.raises(ValueError, match="only hold"):
        zone_table(tmp_path, {resistance.ID: ["I1"], "Cefazolin": [20], "organism": ["E. coli"]})


def test_release_needs_the_measurement_table(tmp_path):
    mic = tmp_path / "mic.csv"
    mic.write_text("isolate_id,Amikacin\nI000001,<=2\n")
    with pytest.raises(SystemExit):
        aggregate.main(["--release", "--mic", str(mic), "--measurements", str(tmp_path / "missing.csv"),
                        "--out", str(tmp_path / "out" / "resistancedb.json")])
    assert not (tmp_path / "out").exists()
