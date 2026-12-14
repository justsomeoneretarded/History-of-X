"""Quota-free date check against stored source extracts."""
from history_of_x import fact_check
from history_of_x.core import read_json, save_json


EVIDENCE = {"sources": [
    {"id": "S1", "extract": "The Battle of Adwa was fought on 1 March 1896. Aksum flourished around 350 AD."},
    {"id": "S2", "extract": "The Derg ruled from 1974 until 1991; unrest grew through the 1970s."},
]}


def scene(scene_id, narration, sources, date_label=""):
    return {"scene_id": scene_id, "chapter": "Roots", "narration": narration,
            "source_ids": sources, "date_label": date_label}


def test_years_are_classified_against_cited_then_other_sources():
    script = {"scenes": [
        scene(1, "In 1896 the armies met at Adwa.", ["S1"]),
        scene(2, "By 1974 the emperor had fallen.", ["S1"]),
        scene(3, "A treaty was signed in 1889.", ["S1"], date_label="1889"),
    ]}
    report = fact_check.check(script, EVIDENCE)
    status = {(f["scene_id"], f["date"]): f["status"] for f in report["findings"]}
    assert status == {(1, "1896"): "supported", (2, "1974"): "in_other_source",
                      (3, "1889"): "unsupported"}
    assert report["unsupported"] == 1 and report["passed"] is False


def test_eras_and_decades_are_recognised():
    found = fact_check.years("Around 350 AD, and later in the 1970s, and 300 BC.")
    assert set(found) == {"350 AD", "1970s", "300 BC"}
    script = {"scenes": [scene(1, "Unrest in the 1970s; Aksum in 350 AD.", ["S1", "S2"])]}
    assert fact_check.check(script, EVIDENCE)["passed"] is True


def test_numbers_that_are_not_years_are_ignored():
    assert fact_check.years("About 100,000 soldiers and 45 rifles.") == {}


def test_run_writes_report_and_skips_without_inputs(tmp_path):
    work, output = tmp_path / "work", tmp_path / "output"
    assert fact_check.run(work, output) is None
    save_json(work / "script.json", {"scenes": [scene(1, "In 1896.", ["S1"])]})
    save_json(work / "research.json", EVIDENCE)
    output.mkdir()
    assert fact_check.run(work, output)["passed"] is True
    assert read_json(output / "fact-check.json")["checked_dates"] == 1
