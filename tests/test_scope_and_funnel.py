import json
from datetime import date
from pathlib import Path

import pytest

from bit.cli import main
from bit.config import load_event_codes, load_scope
from bit.cpc import CpcCode, classify, load_cpc
from bit.funnel import build_funnel, funnel_dict
from bit.maintfee import LapsedPatent, ParseStats, find_lapsed, iter_events
from bit.snapshot import diff_lapsed, read_lapsed, record_snapshot, verify_snapshot, write_lapsed

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def scope():
    return load_scope()


@pytest.fixture(scope="module")
def funnel(scope):
    stats = ParseStats()
    with (FIXTURES / "maintfee_sample.txt").open() as f:
        lapsed = find_lapsed(iter_events(f, stats), load_event_codes())
    with (FIXTURES / "cpc_sample.tsv").open(newline="") as f:
        cpc = load_cpc(f, only=set(lapsed))
    return build_funnel(stats, lapsed, scope, cpc)


def test_primary_is_first_inventive_code(scope):
    r = classify("1", [CpcCode(1, "H01M", False), CpcCode(0, "B65D", True)], scope)
    assert r.primary_class == "B65D"
    assert r.primary_is_inventive
    assert r.in_scope  # via the additional code
    assert r.matched_classes == ("H01M",)


def test_no_inventive_code_falls_back_to_first_by_sequence(scope):
    r = classify("1", [CpcCode(2, "H04W", False), CpcCode(1, "G06F", False)], scope)
    assert r.primary_class == "G06F"
    assert not r.primary_is_inventive


def test_out_of_scope(scope):
    assert not classify("1", [CpcCode(0, "B65D", True)], scope).in_scope


def test_load_cpc_filters_to_requested_patents():
    with (FIXTURES / "cpc_sample.tsv").open(newline="") as f:
        cpc = load_cpc(f, only={"5000009"})
    assert list(cpc) == ["5000009"]
    assert len(cpc["5000009"]) == 2


def test_load_cpc_rejects_wrong_table():
    import io
    with pytest.raises(ValueError):
        load_cpc(io.StringIO("a\tb\n1\t2\n"))


def test_funnel_steps(funnel):
    assert funnel.steps == [
        ("maintenance fee events parsed", 20),
        ("patents lapsed, not reinstated", 9),
        ("utility patents", 8),
        ("granted 1990 or later", 7),
        ("with CPC data", 6),
        ("in an in-scope class", 5),
    ]


def test_funnel_per_class_and_area(funnel):
    assert dict(funnel.per_class) == {"H01M": 2, "G01S": 1, "A61B": 1, "G06F": 1}
    assert dict(funnel.per_area) == {
        "Energy and home": 2, "Location and wireless": 1,
        "Health and fitness": 1, "Gadgets and computers": 1,
    }
    assert funnel.no_inventive_code == 1


def test_funnel_without_cpc_stops_at_grant_year(scope):
    stats = ParseStats()
    with (FIXTURES / "maintfee_sample.txt").open() as f:
        lapsed = find_lapsed(iter_events(f, stats), load_event_codes())
    f = build_funnel(stats, lapsed, scope, None)
    assert f.steps[-1] == ("granted 1990 or later", 7)


def test_funnel_report_marks_confirmed_codes(funnel, scope):
    d = funnel_dict(funnel, ParseStats(), load_event_codes(), scope)
    exp = next(r for r in d["event_codes"] if r["code"] == "EXP.")
    assert exp["confirmed"] is True
    assert [s["step"] for s in d["not_measured"]][0] == "with full text"


def _lp(pid):
    d = date(2000, 1, 1)
    return LapsedPatent(pid, "x", d, d, d, "large")


def test_diff_lapsed():
    diff = diff_lapsed({"1": _lp("1"), "2": _lp("2")}, {"2": _lp("2"), "3": _lp("3")})
    assert diff.newly_lapsed == ["3"]
    assert diff.no_longer_lapsed == ["1"]
    assert diff.unchanged == 1


def test_lapsed_csv_round_trip(tmp_path):
    src = {"5000001": _lp("5000001"), "D400006": _lp("D400006")}
    write_lapsed(src, tmp_path / "l.csv")
    assert read_lapsed(tmp_path / "l.csv") == src


def test_snapshot_checksum_detects_change(tmp_path):
    p = tmp_path / "f.txt"
    p.write_text("a\nb\n")
    snap = record_snapshot("maintfee", p, tmp_path / "data")
    assert snap.lines == 2
    assert verify_snapshot(snap)
    p.write_text("a\nc\n")
    assert not verify_snapshot(snap)


def test_cli_spike_end_to_end(tmp_path, capsys):
    data = tmp_path / "data"
    args = ["spike", "--maintfee", str(FIXTURES / "maintfee_sample.txt"),
            "--cpc", str(FIXTURES / "cpc_sample.tsv"), "--data-dir", str(data)]
    assert main(args + ["--run-id", "r1"]) == 0
    run = data / "runs" / "r1"
    report = json.loads((run / "funnel.json").read_text())
    assert report["steps"][-1] == {"step": "in an in-scope class", "count": 5}
    assert len(report["sources"]) == 2
    assert (run / "in_scope.csv").read_text().count("\n") == 6  # header + 5

    # second run against the first: nothing changed
    assert main(args + ["--run-id", "r2", "--previous", str(run)]) == 0
    diff = json.loads((data / "runs" / "r2" / "funnel.json").read_text())["diff"]
    assert diff == {"previous": str(run), "newly_lapsed": 0, "no_longer_lapsed": 0, "unchanged": 9}
    assert "Unconfirmed status codes in use" not in capsys.readouterr().out


def test_quoted_tsv_with_inventional_type():
    import io
    tsv = ('"patent_id"\t"cpc_sequence"\t"cpc_section"\t"cpc_class"\t"cpc_subclass"\t"cpc_group"\t"cpc_type"\n'
           '"3950001"\t0\t"A"\t"A61"\t"A61B"\t"A61B5/02"\t"inventional"\n')
    cpc = load_cpc(io.StringIO(tsv))
    assert cpc["3950001"] == [CpcCode(0, "A61B", True)]
