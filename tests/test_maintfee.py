from datetime import date
from pathlib import Path

import pytest

from bit.config import load_event_codes
from bit.maintfee import (
    ParseStats,
    find_lapsed,
    is_utility,
    iter_events,
    normalize_patent_number,
    parse_line,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def parsed():
    stats = ParseStats()
    with (FIXTURES / "maintfee_sample.txt").open() as f:
        events = list(iter_events(f, stats))
    return stats, events


@pytest.fixture(scope="module")
def lapsed(parsed):
    return find_lapsed(parsed[1], load_event_codes())


def test_parse_line_fields():
    ev = parse_line("5000001 08123401 Y 19930105 19950207 20030312 EXP.\n")
    assert ev.patent == "5000001"
    assert ev.entity == "small"
    assert ev.filed == date(1993, 1, 5)
    assert ev.granted == date(1995, 2, 7)
    assert ev.event_date == date(2003, 3, 12)
    assert ev.code == "EXP."


@pytest.mark.parametrize("line", [
    "too few fields",
    "5000001 08123401 X 19930105 19950207 20030312 EXP.",  # bad entity flag
    "5000001 08123401 N 1993015 19950207 20030312 EXP.",   # bad date
    "5000001 08123401 N 19931305 19950207 20030312 EXP.",  # month 13
])
def test_parse_line_rejects_malformed(line):
    with pytest.raises(ValueError):
        parse_line(line)


def test_malformed_lines_are_counted_not_fatal(parsed):
    stats, events = parsed
    assert stats.malformed == 1
    assert stats.events == 20
    assert len(events) == 20
    assert "line 18" in stats.malformed_examples[0]


@pytest.mark.parametrize("raw, want", [
    ("05000012", "5000012"),
    (" 5000012 ", "5000012"),
    ("D0400006", "D400006"),
    ("RE034567", "RE34567"),
])
def test_normalize_patent_number(raw, want):
    assert normalize_patent_number(raw) == want


def test_is_utility():
    assert is_utility("5000001")
    assert not is_utility("D400006")
    assert not is_utility("RE34567")


def test_simple_expiry_is_lapsed(lapsed):
    assert lapsed["5000001"].lapsed == date(2003, 3, 12)


def test_reinstated_is_not_lapsed(lapsed):
    assert "5000002" not in lapsed


def test_expired_again_after_reinstatement_is_lapsed_with_latest_date(lapsed):
    assert lapsed["5000003"].lapsed == date(2010, 5, 5)


def test_same_day_reinstatement_wins(lapsed):
    assert "5000004" not in lapsed


def test_petition_granted_counts_as_reinstatement(lapsed):
    assert "5000013" not in lapsed


def test_fee_payments_alone_do_not_lapse(lapsed):
    assert "5000011" not in lapsed


def test_leading_zero_patent_number_normalized(lapsed):
    assert "5000012" in lapsed


def test_lapsed_set(lapsed):
    assert set(lapsed) == {
        "5000001", "5000003", "4800005", "D400006", "5000007",
        "5000008", "5000009", "5000010", "5000012",
    }


def test_unknown_codes_are_other():
    codes = load_event_codes()
    assert codes.role("M1551") == "other"
    assert codes.role("EXP.") == "expire"
    assert codes.role("EXPX") == "reinstate"


def test_zip_with_description_file_reads_events_file():
    from bit.maintfee import open_text
    stats = ParseStats()
    with open_text(FIXTURES / "maintfee_sample.zip") as f:
        events = list(iter_events(f, stats))
    assert len(events) == 20


def test_real_format_line_with_padding_and_crlf():
    ev = parse_line("0000010000000 14643719 N 20150310 20180619 20180315 PTGR \r\n")
    assert ev.patent == "10000000"
    assert ev.code == "PTGR"


def test_micro_entity_flag():
    ev = parse_line("0000010000004 14973198 M 20151217 20180619 20251217 M3552")
    assert ev.entity == "micro"
