from datetime import date

import pytest

from modules.rules.dates import find_dates

FRIDAY = date(2026, 12, 11)  # the dev cases are said on Friday 11 December 2026


def found(text: str, today: date = FRIDAY) -> list[tuple[str, str, bool]]:
    return [(text[d.start : d.end], d.value, d.time_only) for d in find_dates(text, today)]


@pytest.mark.parametrize(
    ("text", "said", "value"),
    [
        ("do it today", "today", "2026-12-11"),
        ("call him tomorrow", "tomorrow", "2026-12-12"),
        ("the day after tomorrow", "the day after tomorrow", "2026-12-13"),
        ("send it on Monday", "Monday", "2026-12-14"),
        ("next Monday", "next Monday", "2026-12-14"),
        ("this Thursday", "this Thursday", "2026-12-17"),
        ("by the 20th of December", "20th of December", "2026-12-20"),
        ("on December 3", "December 3", "2027-12-03"),  # already past this year
        ("in 3 days", "in 3 days", "2026-12-14"),
        ("in two weeks", "in two weeks", "2026-12-25"),
        ("before the end of the month", "the end of the month", "2026-12-31"),
        ("by end of January", "end of January", "2027-01-31"),
    ],
)
def test_days(text: str, said: str, value: str):
    assert found(text) == [(said, value, False)]


def test_the_same_weekday_as_today_means_next_week():
    assert found("on Friday") == [("Friday", "2026-12-18", False)]


@pytest.mark.parametrize(
    ("text", "said", "value"),
    [
        ("Monday at 11", "Monday at 11", "2026-12-14T11:00"),  # no a.m. or p.m.: morning
        ("tomorrow at 2", "tomorrow at 2", "2026-12-12T14:00"),  # 1 to 6: afternoon
        ("tomorrow at 2 p.m.", "tomorrow at 2 p.m.", "2026-12-12T14:00"),
        ("Thursday at 9:30 pm", "Thursday at 9:30 pm", "2026-12-17T21:30"),
        ("tomorrow at noon", "tomorrow at noon", "2026-12-12T12:00"),
    ],
)
def test_day_with_time(text: str, said: str, value: str):
    assert found(text) == [(said, value, False)]


def test_a_time_alone_is_today_and_marked_time_only():
    assert found("move it to 5 pm") == [("5 pm", "2026-12-11T17:00", True)]
    assert found("remind me at 4") == [("4", "2026-12-11T16:00", True)]


def test_a_bare_number_is_not_a_time():
    assert found("buy 5 apples") == []
    assert found("80% is done, 20% remaining") == []


def test_several_dates_in_one_input():
    got = found("draft it by Monday and send it Thursday")
    assert [g[1] for g in got] == ["2026-12-14", "2026-12-17"]


def test_the_year_rolls_over():
    assert found("on Monday", date(2026, 12, 30)) == [("Monday", "2027-01-04", False)]


@pytest.mark.parametrize(
    ("text", "said", "value"),
    [
        ("move it to the 20th", "20th", "2026-12-20"),
        ("pay before 30th", "30th", "2026-12-30"),
        ("12th morning I will go", "12th", "2026-12-12"),
        ("on the 14th at 5 pm", "14th at 5 pm", "2026-12-14T17:00"),
        ("by the 31st", "31st", "2026-12-31"),
    ],
)
def test_a_day_of_the_month_alone(text: str, said: str, value: str):
    found = find_dates(text, FRIDAY)
    assert [(text[f.start : f.end], f.value) for f in found] == [(said, value)]


@pytest.mark.parametrize(
    "text", ["the 2nd floor", "pay the 3rd instalment", "the 4th item on the list", "on 20"]
)
def test_an_ordinal_that_is_not_a_date(text: str):
    assert find_dates(text, FRIDAY) == []


def test_the_31st_skips_a_short_month():
    assert find_dates("by the 31st", date(2027, 2, 3))[0].value == "2027-03-31"


@pytest.mark.parametrize(
    ("text", "said", "value"),
    [
        ("meeting Saturday 5 p.m.", "Saturday 5 p.m.", "2026-12-12T17:00"),
        ("call him tonight at 9", "tonight at 9", "2026-12-11T21:00"),
        ("remind me at 8 tonight", "8 tonight", "2026-12-11T20:00"),
        ("Saturday the 19th", "Saturday the 19th", "2026-12-19"),
        ("the 28th principal said", "28th", "2026-12-28"),
    ],
)
def test_spoken_day_and_time_shapes(text: str, said: str, value: str):
    assert found(text) == [(said, value, False)]
