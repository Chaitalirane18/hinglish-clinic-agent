"""Reference "today" is Friday 2026-12-18 (IST) unless a case says otherwise."""
import pytest

from app.hinglish_datetime import coerce_date, coerce_time, normalise, normalise_date, normalise_time, resolve_today

TODAY = "2026-12-18"

# (utterance, expected_date, expected_time)
CASES = [
    ("kal shaam 5 baje", "2026-12-19", "17:00"),
    ("parso subah 10 bje", "2026-12-20", "10:00"),
    ("agle somvar", "2026-12-21", None),
    ("aaj dopahar 2 baje", "2026-12-18", "14:00"),
    ("15 tareekh", "2027-01-15", None),
    ("next friday", "2026-12-25", None),
    ("kal", "2026-12-19", None),
    ("aaj", "2026-12-18", None),
    ("parso", "2026-12-20", None),
    ("tomorrow 11 am", "2026-12-19", "11:00"),
    ("day after tomorrow 4 pm", "2026-12-20", "16:00"),
    ("today 3:30 pm", "2026-12-18", "15:30"),
    ("25 tareekh ko subah 11 baje", "2026-12-25", "11:00"),
    ("18 tareekh", "2026-12-18", None),
    ("20th", "2026-12-20", None),
    ("5 january", "2027-01-05", None),
    ("jan 5", "2027-01-05", None),
    ("22 december 10:30", "2026-12-22", "10:30"),
    ("2026-12-24", "2026-12-24", None),
    ("24/12", "2026-12-24", None),
    ("24/12/2026", "2026-12-24", None),
    ("01/02/27", "2027-02-01", None),
    ("3 din baad", "2026-12-21", None),
    ("teen din baad", "2026-12-21", None),
    ("in 2 days", "2026-12-20", None),
    ("1 hafte baad", "2026-12-25", None),
    ("ek hafte baad", "2026-12-25", None),
    ("in 2 weeks", "2027-01-01", None),
    ("agle hafte", "2026-12-25", None),
    ("agle hafte mangalvar", "2026-12-22", None),
    ("next monday", "2026-12-21", None),
    ("somvar", "2026-12-21", None),
    ("shukravar", "2026-12-25", None),
    ("is shukravar", "2026-12-18", None),
    ("agle shanivar", "2026-12-19", None),
    ("ravivar ko", "2026-12-20", None),
    ("budhvar subah 9 baje", "2026-12-23", "09:00"),
    ("kal subah 9:15 baje", "2026-12-19", "09:15"),
    ("kal subah 9.15 baje", "2026-12-19", "09:15"),
    ("31 tareekh", "2026-12-31", None),
    ("कल शाम 5 बजे", "2026-12-19", "17:00"),
    ("परसों सुबह १० बजे", "2026-12-20", "10:00"),
    ("hello there", None, None),
    ("", None, None),
]

TIME_CASES = [
    ("10 baje", "10:00"), ("5 baje", "17:00"), ("2 baje", "14:00"), ("12 baje", "12:00"),
    ("subah 8 baje", "08:00"), ("shaam 6 baje", "18:00"), ("raat 9 baje", "21:00"), ("dopahar 12 baje", "12:00"),
    ("saadhe 5 baje", "17:30"), ("dedh baje", "13:30"), ("dhai baje", "14:30"), ("sawa 4 baje", "16:15"),
    ("paune 5 baje", "16:45"), ("5 pm", "17:00"), ("5pm", "17:00"), ("9 am", "09:00"), ("12 am", "00:00"),
    ("12 pm", "12:00"), ("17:45", "17:45"), ("paanch baje", "17:00"), ("das baje", "10:00"),
    ("subah 11:30", "11:30"), ("10 baje subah", "10:00"), ("tomorrow morning 10", "10:00"),
    ("shaam 5", "17:00"), ("dopahar 2 bje", "14:00"), ("raat 12 baje", "00:00"), ("5 bajke 15 minute", "17:15"),
    ("at 4", "16:00"), ("nothing here", None),
]


@pytest.mark.parametrize("text,exp_date,exp_time", CASES)
def test_normalise_phrases(text, exp_date, exp_time):
    r = normalise(text, TODAY)
    assert (r.date, r.time) == (exp_date, exp_time)


@pytest.mark.parametrize("text,expected", TIME_CASES)
def test_time_only(text, expected):
    assert normalise_time(text) == expected


def test_case_count_is_at_least_forty():
    assert len(CASES) + len(TIME_CASES) >= 40


def test_end_of_month_rollover_skips_short_months():
    # today 30 Jan: "29 tareekh" -> Feb 2027 has no 29th -> March 29
    assert normalise_date("29 tareekh", "2027-01-30") == "2027-03-29"


def test_year_rollover_for_relative_days():
    assert normalise_date("parso", "2026-12-31") == "2027-01-02"


def test_leap_day():
    assert normalise_date("29 february", "2027-12-01") == "2028-02-29"


def test_today_from_aware_datetime_uses_ist():
    # 20:00 UTC on the 18th is already 01:30 IST on the 19th -> "kal" is the 20th
    assert normalise_date("kal", "2026-12-18T20:00:00+00:00") == "2026-12-20"
    assert normalise_date("kal", "2026-12-18T23:30:00+05:30") == "2026-12-19"


def test_resolve_today_date_only():
    assert resolve_today("2026-12-18").isoformat() == "2026-12-18"


def test_coerce_passthrough_and_phrases():
    assert coerce_date("2026-12-24", TODAY) == "2026-12-24"
    assert coerce_date("kal", TODAY) == "2026-12-19"
    assert coerce_date("gibberish", TODAY) == "gibberish"
    assert coerce_time("17:30") == "17:30"
    assert coerce_time("5 baje") == "17:00"
    assert coerce_time("???") == "???"
