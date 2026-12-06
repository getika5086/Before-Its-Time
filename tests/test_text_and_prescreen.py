import csv
import io
import zipfile
from pathlib import Path

import pytest

from bit.cli import main
from bit.config import load_scope
from bit.prescreen import load_prescreen, screen, sentences
from bit.sample import pick_balanced
from bit.text import iter_text, load_text, text_quality

FIXTURES = Path(__file__).parent / "fixtures"
CFG = load_prescreen()

FILLER = ("The device includes a housing, a controller and a display. The controller reads the sensor "
          "and updates the display at a fixed interval. ") * 20


def _zip_table(path: Path, header: list[str], rows: list[list[str]]):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", quoting=csv.QUOTE_NONNUMERIC)
    w.writerow(header)
    w.writerows(rows)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(path.name.removesuffix(".zip"), buf.getvalue())


@pytest.mark.parametrize("sentence, kind", [
    ("Such sensors remain prohibitively expensive for consumer use.", "cost"),
    ("The cost of the cells is a major barrier to adoption.", "cost"),
    ("Existing designs suffer from short battery life.", "energy"),
    ("The high power consumption of the receiver limits portability.", "energy"),
    ("The recognition step is computationally intensive.", "compute"),
    ("Handheld units have limited memory capacity.", "storage"),
    ("Such units are too bulky to wear.", "size_weight"),
    ("Low bandwidth links make streaming impractical.", "connectivity"),
])
def test_patterns_catch_constraint_language(sentence, kind):
    r = screen("1", sentence, CFG)
    assert kind in r.types
    assert r.passed


@pytest.mark.parametrize("sentence", [
    "The battery is housed in the rear compartment.",
    "A cost-effective method of assembling the frame is described.",
    "The memory stores the calibration table.",
    "The antenna has a range of 10 meters.",
])
def test_patterns_ignore_neutral_language(sentence):
    assert not screen("1", sentence, CFG).passed


def test_general_limit_alone_does_not_pass():
    r = screen("1", "Such a system is not yet practical.", CFG)
    assert r.types == ["general_limit"]
    assert not r.passed


def test_hits_keep_sentence_verbatim():
    text = "Intro sentence here. The cells are too expensive for most buyers. Closing line."
    r = screen("1", text, CFG)
    assert [h.sentence for h in r.hits] == ["The cells are too expensive for most buyers."]


def test_sentence_split_handles_newlines():
    assert sentences("One line.\nTwo  lines here. Three.") == ["One line.", "Two lines here.", "Three."]


def test_text_quality_ok_for_clean_prose():
    assert text_quality(FILLER).ok


def test_text_quality_flags_short_text():
    q = text_quality("Too short.")
    assert not q.ok and "shorter" in q.reason


def test_text_quality_flags_ocr_damage():
    junk = "Th~ dev!ce 1nc|udes a h0us1ng w1th @ c0ntr0||er; ^^ %$# ~~ " * 80
    q = text_quality(junk)
    assert not q.ok and "OCR" in q.reason


def test_text_quality_counts_hyphen_breaks():
    assert text_quality(FILLER + " the con- troller and the dis- play").hyphen_breaks == 2


def test_iter_text_reads_quoted_zip(tmp_path):
    z = tmp_path / "g_patent_abstract.tsv.zip"
    _zip_table(z, ["patent_id", "patent_abstract"], [["5000001", "A battery pack."], ["9999999", "Other."]])
    assert load_text(z, "abstract", only={"5000001"}) == {"5000001": "A battery pack."}


def test_iter_text_rejects_wrong_table():
    with pytest.raises(ValueError, match="no patent_id/description"):
        list(iter_text(io.StringIO("patent_id\tpatent_title\n1\tX\n"), "description"))


def test_pick_balanced_round_robin_and_stable():
    cands = {f"{c}{i}": c for c in "ABC" for i in range(10)}
    cands.update({"D0": "D"})
    picked = pick_balanced(cands, 7, seed=1)
    assert len(picked) == 7
    assert sorted(cands[p] for p in picked) == ["A", "A", "B", "B", "C", "C", "D"]
    assert picked == pick_balanced(cands, 7, seed=1)


def test_prescreen_and_sample_end_to_end(tmp_path, capsys):
    data = tmp_path / "data"
    assert main(["spike", "--maintfee", str(FIXTURES / "maintfee_sample.txt"),
                 "--cpc", str(FIXTURES / "cpc_sample.tsv"), "--data-dir", str(data), "--run-id", "r"]) == 0
    run = data / "runs" / "r"
    in_scope = ["5000001", "5000003", "5000009", "5000010", "5000012"]

    abstracts = tmp_path / "g_patent_abstract.tsv.zip"
    _zip_table(abstracts, ["patent_id", "patent_abstract"],
               [["5000001", "A wearable monitor. Batteries remain prohibitively expensive."],
                ["5000003", "A locator."], ["5000009", "A pack."], ["5000010", "A sensor."],
                ["5000012", "An input device."], ["4800005", "Too expensive, but out of scope."]])
    assert main(["prescreen", "--run", str(run), "--abstracts", str(abstracts)]) == 0
    out = capsys.readouterr().out
    assert "with abstract: 5 · passed: 1 (20.0%)" in out

    desc = tmp_path / "g_detail_desc_text_1995.tsv.zip"
    _zip_table(desc, ["patent_id", "description_text", "description_length"],
               [[p, FILLER + (" The receiver has high power consumption." if p == "5000003" else ""), 1]
                for p in in_scope + ["4800005"]])
    titles = tmp_path / "g_patent.tsv.zip"
    _zip_table(titles, ["patent_id", "patent_date", "patent_title"], [[p, "1995-01-01", f"Title {p}"] for p in in_scope])

    assert main(["sample", "--run", str(run), "--desc", str(desc), "--titles", str(titles),
                 "--abstracts", str(abstracts), "--n", "4"]) == 0
    out = capsys.readouterr().out
    assert "Sample: 4 patents (1995: 4)" in out
    rows = list(csv.DictReader((run / "sample" / "sample.csv").open()))
    assert len(rows) == 4
    assert {r["class"] for r in rows} == {"A61B", "G01S", "G06F", "H01M"}  # one per class
    assert all(r["text_ok"] == "Y" and r["title"].startswith("Title") for r in rows)
    assert next(r for r in rows if r["patent"] == "5000003")["desc_passed"] == "Y"
    assert (run / "sample" / "text" / "5000003.txt").exists()
    assert "high power consumption" in (run / "sample" / "hits.md").read_text()

    assert main(["prescreen", "--run", str(run), "--desc", str(desc)]) == 0
    out = capsys.readouterr().out
    assert "Screened: 5 · text OK: 5 · passed: 1 (20.0%)" in out
    import json
    hits = [json.loads(l) for l in (run / "prescreen_hits.jsonl").read_text().splitlines()]
    assert [h["patent"] for h in hits] == ["5000003"]
    assert hits[0]["hits"][0]["sentence"] == "The receiver has high power consumption."


def test_text_quality_accepts_glued_reference_numerals():
    # PatentsView 2013+ text glues drawing numbers to words; that is not OCR damage.
    text = ("The support member120is attached to the portion30of the housing assembly45, e.g., by "
            "screws. See FIG. 5A where X2 = 3 and the CO2-removal unit12is shown. ") * 40
    assert text_quality(text).ok
