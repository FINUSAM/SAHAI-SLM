"""The next due date of a repeating task once it is done (decision rules 8 and 15)."""

from datetime import date

import pytest

from modules.rules.default import DefaultRules
from modules.rules.fake import FakeRules
from modules.rules.repeats import find_repeats, next_after, next_due

SAT = date(2026, 12, 12)  # a Saturday


@pytest.mark.parametrize(
    ("rule", "base", "expected"),
    [
        ("FREQ=DAILY", "2026-12-12", "2026-12-13"),
        ("FREQ=DAILY;INTERVAL=3", "2026-12-30", "2027-01-02"),
        ("FREQ=WEEKLY", "2026-12-12", "2026-12-19"),
        ("FREQ=WEEKLY;INTERVAL=2", "2026-12-12", "2026-12-26"),
        ("FREQ=WEEKLY;BYDAY=MO,TH", "2026-12-14", "2026-12-17"),  # Monday -> Thursday
        ("FREQ=WEEKLY;BYDAY=MO,TH", "2026-12-17", "2026-12-21"),  # Thursday -> Monday
        ("FREQ=WEEKLY;BYDAY=SA", "2026-12-12", "2026-12-19"),  # never the same day
        ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "2026-12-11", "2026-12-14"),  # Friday -> Monday
        ("FREQ=MONTHLY;BYMONTHDAY=5", "2026-12-05", "2027-01-05"),
        ("FREQ=MONTHLY;BYMONTHDAY=31", "2027-01-31", "2027-03-31"),  # February has no 31st
        ("FREQ=MONTHLY;BYMONTHDAY=5", "2026-12-20", "2027-01-05"),  # paid late: next 5th
        ("FREQ=MONTHLY", "2026-01-31", "2026-02-28"),
        ("FREQ=MONTHLY;INTERVAL=6", "2026-12-12", "2027-06-12"),
        ("FREQ=YEARLY", "2028-02-29", "2029-02-28"),
    ],
)
def test_next_after(rule, base, expected):
    assert next_after(rule, date.fromisoformat(base)).isoformat() == expected


def test_every_rule_the_patterns_write_is_understood():
    phrases = ["every day", "every weekday", "every Monday and Thursday", "every other week",
               "every 3 months", "on the 5th of every month", "yearly", "every six months"]  # fmt: skip
    for phrase in phrases:
        (found,) = find_repeats(phrase, SAT)
        assert next_after(found.rule, SAT) > SAT


def test_counted_from_due_or_from_completion():
    rule = "FREQ=MONTHLY;BYMONTHDAY=5"
    assert next_due(rule, "due", "2026-12-05", SAT) == "2027-01-05"
    assert next_due(rule, None, "2026-12-05T10:00", SAT) == "2027-01-05T10:00"  # time kept
    assert next_due("FREQ=MONTHLY;INTERVAL=6", "completion", "2026-10-01", SAT) == "2027-06-12"
    assert next_due("FREQ=WEEKLY", "due", None, SAT) == "2026-12-19"  # no due: from today


def test_an_unknown_rule_is_refused():
    for rule in ["FREQ=HOURLY", "FREQ=DAILY;COUNT=3", "FREQ=DAILY;INTERVAL=0"]:
        with pytest.raises(ValueError):
            next_after(rule, SAT)


def test_both_engines_give_the_same_date():
    args = ("FREQ=WEEKLY;BYDAY=SU", "due", "2026-12-13T09:00", SAT)
    assert DefaultRules().next_due(*args) == FakeRules().next_due(*args) == "2026-12-20T09:00"
