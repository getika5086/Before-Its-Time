import json
import shutil
from pathlib import Path

import pytest

from bit.build import build_dataset, build_record
from bit.config import CONFIG_DIR
from bit.curves import Curve, compare, load_registry, match_curve, readiness, times
from bit.plain import clean, first_sentence
from bit import site as site_mod
from bit.site import build_site, clean_quote, money

REG = load_registry()
AREAS = {"G06F": "Gadgets and computers", "H01M": "Energy and home", "H04W": "Location and wireless", "A61B": "Health and fitness"}


def test_registry_loads_and_curves_are_sane():
    assert len(REG.curves) >= 8
    for c in REG.curves.values():
        assert c.direction in ("up", "down")
        assert all(v > 0 for v in c.points.values())
        for k in ("name", "unit", "source", "url", "held_back", "change_phrase", "plain_thing"):
            assert c.meta[k]
        assert "{n}" in c.meta["change_phrase"]


def test_value_at_interpolates_on_log_scale_and_never_extrapolates():
    c = Curve("x", {"direction": "down"}, {2000: 100.0, 2010: 1.0})
    assert c.value_at(2005) == pytest.approx(10.0)
    assert c.value_at(2000) == 100.0
    assert c.value_at(1999) is None
    assert c.value_at(2011) is None


def test_compare_direction_and_threshold():
    down = compare(REG, "memory_dram_usd_per_gb", 1995)
    assert down["checkable"] and down["factor"] > 1000 and down["cleared"]
    up = compare(REG, "battery_li_ion_wh_per_kg", 2010)
    assert up["checkable"] and 1 < up["factor"] < 2 and not up["cleared"]
    early = compare(REG, "mobile_peak_mbps", 1990)
    assert not early["checkable"] and "starts in 1992" in early["why_not"]
    assert not compare(REG, None, 2000)["checkable"]


def test_readiness_bands():
    assert readiness(REG, 50) == "ready"
    assert readiness(REG, 10) == "ready"
    assert readiness(REG, 3) == "closer"
    assert readiness(REG, 1.5) == "unknown"
    assert readiness(REG, None) == "unknown"


@pytest.mark.parametrize("ctype,sentence,cls,expected", [
    ("cost", "The cost of rechargeable batteries is prohibitive.", "A61B", "battery_li_ion_usd_per_kwh"),
    ("energy", "Battery life is too short for all-day use.", "A61B", "battery_li_ion_wh_per_kg"),
    ("cost", "Photovoltaic modules remain too expensive.", "H02J", "solar_pv_module_usd_per_w"),
    ("cost", "Such a large memory is too expensive.", "G06F", "memory_dram_usd_per_gb"),
    ("storage", "Disk storage of every frame is costly.", "G06F", "storage_disk_usd_per_gb"),
    ("connectivity", "Bandwidth on the wireless link is limited.", "H04W", "mobile_peak_mbps"),
    ("compute", "The algorithm is computationally expensive.", "G06F", "compute_usd_per_gflops"),
    ("energy", "The display has high power consumption.", "G06F", "compute_per_kwh_index"),
    ("size_weight", "The circuitry is too bulky for a handheld.", "G06F", "transistors_per_chip"),
    ("cost", "Machining the housing is expensive.", "A61B", None),
])
def test_match_curve_rules(ctype, sentence, cls, expected):
    assert match_curve(ctype, sentence, "", "A device", cls) == expected


def test_times_formatting():
    assert times(3.42) == "3.4"
    assert times(18.4) == "18"
    assert times(118.2) == "120"
    assert times(41234) == "41,000"
    assert times(2_238_489) == "2.2 million"


def test_money_formatting():
    assert money(44578.67, "US$ per gigabyte") == "$44,579"
    assert money(1.0884, "US$ per gigabyte") == "$1.09"
    assert money(0.0106, "US$ per gigabyte") == "$0.011"
    assert money(2_300_000_000, "transistors") == "2.3 billion"


def test_plain_clean_and_fallbacks():
    assert clean({"plain_title": "a pocket GPS for hikers.", "one_line": "It shows where you are"}, "T") == {
        "plain_title": "A pocket GPS for hikers", "one_line": "It shows where you are."}
    assert clean({"plain_title": "x", "one_line": "short"}, "T") == {"plain_title": "", "one_line": ""}
    assert first_sentence("A device for X. It also does Y.") == "A device for X."
    assert first_sentence("") == ""


def _judged(patent="5000001", cls="G06F", sentence="Such a large memory is too expensive.", ctype="cost", what=""):
    return {"patent": patent, "grant_year": 1999, "class": cls, "title": "Memory system", "passed": True,
            "judgments": [{"sentence": sentence, "prescreen_type": "cost", "verdict": "yes", "type": ctype,
                           "what_was_limited": what, "reason": "r"},
                          {"sentence": "Unrelated sentence.", "prescreen_type": "cost", "verdict": "no", "type": "none",
                           "what_was_limited": "", "reason": "r"}]}


DATES = {"filed": "1995-03-01", "granted": "1999-01-05", "lapsed": "2003-02-10"}


def test_build_record_headline_and_templates():
    r = build_record(_judged(), DATES, {"plain_title": "A shared supercomputer memory", "one_line": "Lets many users share one memory."},
                     "", REG, AREAS)
    assert r["readiness"] == "ready"
    assert r["display_title"] == "A shared supercomputer memory"
    assert r["held_back"] == "memory chips cost too much"
    assert r["changed"].startswith("the same amount of memory costs about ")
    assert r["patent_status"] == "Ended in 2003, when the owner stopped paying the 3½-year renewal fee."
    assert len(r["constraints"]) == 1  # "no" verdicts are not published
    assert r["constraints"][0]["quote"] == "Such a large memory is too expensive."


def test_build_record_not_checkable_falls_back():
    r = build_record(_judged(sentence="Machining the housing is expensive.", cls="A61B"), DATES, None,
                     "A tool for surgeons. More text.", REG, AREAS)
    assert r["readiness"] == "unknown"
    assert r["display_title"] == "Memory system"
    assert r["one_line"] == "A tool for surgeons."
    assert r["held_back"] == "a key part cost too much"
    assert r["changed"] == "we can't measure this one yet"


@pytest.fixture
def run_dir(tmp_path):
    run = tmp_path / "runs" / "r1"
    (run / "judge").mkdir(parents=True)
    rows = [_judged("5000001"), _judged("5000002", "A61B", "Machining the housing is expensive."),
            _judged("5000003", "H04W", "Bandwidth on the wireless link is limited.", "connectivity")]
    rows.append({**_judged("5000004"), "passed": False})
    (run / "judge" / "judgments.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (run / "judge" / "plain.json").write_text(json.dumps({"5000001": {"plain_title": "A <b>shared</b> memory", "one_line": "x" * 20 + "."}}))
    (run / "lapsed.csv").write_text("patent,application,filed,granted,lapsed,entity\n" + "".join(
        f"500000{n},1,1995-03-01,1999-01-05,2003-02-10,large\n" for n in range(1, 5)))
    return run


def test_build_dataset_and_site_end_to_end(run_dir, tmp_path, monkeypatch):
    ds = tmp_path / "dataset"
    meta = build_dataset(run_dir, ds)
    assert meta["ideas"] == 3  # the not-passed patent is left out
    assert meta["by_readiness"]["ready"] == 2 and meta["by_readiness"]["unknown"] == 1
    assert (ds / "ideas.csv").read_text().count("\n") == 4
    out = tmp_path / "site"
    n = build_site(ds, out)
    assert n == 5 + 3 * 2
    for p in ("index.html", "too-early.html", "explore.html", "how.html", "research.html", "idea/5000001.html", "record/5000002.html",
              "assets/style.css", "assets/explore.js", "assets/ideas.js", "data/ideas.json"):
        assert (out / p).exists(), p
    page = (out / "idea" / "5000001.html").read_text()
    assert "A &lt;b&gt;shared&lt;/b&gt; memory" in page and "<b>shared</b>" not in page  # escaped
    assert "Such a large memory is too expensive." in page
    assert "https://patents.google.com/patent/US5000001" in page
    assert "What the patent describes" not in page  # no abstract in this fixture
    idx = json.loads((out / "assets" / "ideas.js").read_text()[len("window.IDEAS="):-2])
    assert all("k" in x for x in idx)
    ab = build_record(_judged(), DATES, None, "A memory   system for many users.", REG, AREAS)
    assert ab["abstract"] == "A memory system for many users." and not ab["one_line_is_plain"]
    assert "second AI model" not in page
    assert "Unrelated sentence." not in page
    assert "<\\u002f" not in (out / "assets" / "ideas.js").read_text()
    assert "<" not in (out / "assets" / "ideas.js").read_text()
    # every relative link resolves
    import re
    for html in out.rglob("*.html"):
        for href in re.findall(r'href="([^"#?:]+)', html.read_text()):
            if href.startswith(("http", "mailto")):
                continue
            assert (html.parent / href).resolve().exists(), f"{html.name} -> {href}"


def test_clean_quote_drops_glued_reference_numbers():
    assert clean_quote("the device108may have less power than a VPS114that") == "the device may have less power than a VPS that"
    assert clean_quote("Bandwidth of 54 megabits per second.") == "Bandwidth of 54 megabits per second."


def test_picks_render_on_home_story_page_and_idea_page(run_dir, tmp_path, monkeypatch):
    cfg = tmp_path / "config"
    cfg.mkdir()
    shutil.copy(CONFIG_DIR / "site.json", cfg / "site.json")
    (cfg / "picks.json").write_text(json.dumps({"picks": [
        {"patent": "5000001", "headline": "Shared <memory> for all", "today": "Cloud computers now share memory."},
        {"patent": "9999999", "headline": "Missing", "today": "Skipped."}]}))
    monkeypatch.setattr(site_mod, "CONFIG_DIR", cfg)
    ds = tmp_path / "dataset"
    build_dataset(run_dir, ds)
    out = tmp_path / "site"
    build_site(ds, out)
    home = (out / "index.html").read_text()
    assert "Called it too early" in home and "class=\"pcols\"" in home and "class=\"fcard\"" in home and "Shared &lt;memory&gt; for all" in home and "Missing" not in home
    story = (out / "too-early.html").read_text()
    assert "Cloud computers now share memory." in story and "Such a large memory is too expensive." in story
    assert "Cloud computers now share memory." in (out / "idea" / "5000001.html").read_text()
    assert "Cloud computers now share memory." not in (out / "idea" / "5000002.html").read_text()


def test_real_picks_are_all_published_ideas():
    ideas = Path(__file__).resolve().parents[1] / "dataset" / "ideas.json"
    if not ideas.exists():
        pytest.skip("no dataset built")
    published = {i["patent"] for i in json.loads(ideas.read_text())["ideas"]}
    picks = json.loads((CONFIG_DIR / "picks.json").read_text())["picks"]
    assert len(picks) == 30 and len({p["patent"] for p in picks}) == 30
    assert all(p["patent"] in published and p["headline"] and p["today"] for p in picks)


def test_clean_quote_keeps_single_letter_labels():
    assert clean_quote("the radio IP network10A and the M300 server") == "the radio IP network and the M300 server"
    assert clean_quote("the M300complement it") == "the M300 complement it"


def test_owners_scan_counts_companies_people_and_idea_owners(run_dir, tmp_path):
    import io
    from bit.owners import read_lapsed, scan_assignees, short_name

    assert short_name("International Business Machines Corporation") == "IBM"
    assert short_name("Microsoft Corporation") == "Microsoft"
    assert short_name("Sony  Corporation") == "Sony"
    assert short_name("Nokia Technologies Oy") == "Nokia"
    assert short_name("SAMSUNG DISPLAY CO., LTD.") == "Samsung" and short_name("HITACHI, LTD.") == "Hitachi"
    # 5000001-5000004 lapsed (granted 1999); window is 5000001..5000004
    lapsed, window = read_lapsed(run_dir / "lapsed.csv")
    assert window == (5000001, 5000004) and lapsed[5000001] == "3½-year"
    head = "patent_id\tassignee_sequence\tassignee_id\tdisambig_assignee_individual_name_first\tdisambig_assignee_individual_name_last\tdisambig_assignee_organization\tassignee_type\tlocation_id\n"
    rows = ['"5000001"\t"0"\t"a"\t""\t""\t"International Business Machines Corporation"\t"2"\t""',
            '"5000001"\t"1"\t"b"\t""\t""\t"Other Inc."\t"2"\t""',
            '"5000002"\t"0"\t"c"\t"Ann"\t"Lee"\t""\t"4"\t""',
            '"5000003"\t"0"\t"a"\t""\t""\t"International Business Machines Corp."\t"2"\t""',
            '"4000000"\t"0"\t"a"\t""\t""\t"International Business Machines Corporation"\t"2"\t""']
    out = scan_assignees(io.StringIO(head + "\n".join(rows) + "\n"), lapsed, window, {"5000001", "5000002", "5000004"})
    assert out["owners"]["5000001"] == {"owner": "IBM", "owner_full": "International Business Machines Corporation", "owner_kind": "company"}
    assert out["owners"]["5000002"]["owner"] == "Ann Lee" and out["owners"]["5000002"]["owner_kind"] == "person"
    assert "5000004" not in out["owners"]  # no assignee: owned by the inventors
    c = out["companies"]
    assert c["patents"] == 4 and c["let_go"] == 4
    assert c["by_owner_kind"]["company"] == {"patents": 2, "let_go": 2}
    assert c["by_owner_kind"]["inventors"] == {"patents": 1, "let_go": 1}
    assert c["top"] == []  # under the 200-patent floor


def test_gave_up_page_and_owner_on_idea_pages(run_dir, tmp_path):
    owners = run_dir / "owners"
    owners.mkdir()
    (owners / "owners.json").write_text(json.dumps({"5000001": {"owner": "IBM", "owner_full": "International Business Machines Corporation", "owner_kind": "company"}}))
    (owners / "companies.json").write_text(json.dumps({
        "window": [1990, 2013], "patent_range": [1, 10], "patents": 1000, "let_go": 400,
        "by_owner_kind": {"company": {"patents": 700, "let_go": 250}, "inventors": {"patents": 300, "let_go": 150}},
        "stages": {"3½-year": 200, "7½-year": 120, "11½-year": 80},
        "top": [{"name": "IBM", "full_name": "International Business Machines Corporation", "patents": 6000, "let_go": 2400,
                 "share": 0.4, "stages": {"3½-year": 1, "7½-year": 1, "11½-year": 1}}]}))
    ds = tmp_path / "dataset"
    build_dataset(run_dir, ds)
    ideas = {i["patent"]: i for i in json.loads((ds / "ideas.json").read_text())["ideas"]}
    assert ideas["5000001"]["owner"] == "IBM" and ideas["5000002"]["owner"] == "the inventors"
    out = tmp_path / "site"
    build_site(ds, out)
    page = (out / "gave-up.html").read_text()
    assert "Patents big companies gave up" in page and "2,400" in page and "40%" in page and "idea/5000001.html" in page
    assert "Owned by IBM" in (out / "idea" / "5000001.html").read_text()
    assert "gave-up.html" in (out / "index.html").read_text()
    assert '"ibm"' not in (out / "assets" / "ideas.js").read_text() and "ibm" in (out / "assets" / "ideas.js").read_text()
