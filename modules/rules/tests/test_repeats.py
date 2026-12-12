from datetime import date

import pytest

from modules.rules.repeats import find_repeats

FRIDAY = date(2026, 12, 11)


@pytest.mark.parametrize(
    ("text", "rule", "next_date"),
    [
        ("pay it every month on the 5th", "FREQ=MONTHLY;BYMONTHDAY=5", "2027-01-05"),
        ("the 12th of every month", "FREQ=MONTHLY;BYMONTHDAY=12", "2026-12-12"),
        ("every Monday and Thursday", "FREQ=WEEKLY;BYDAY=MO,TH", "2026-12-14"),
        ("every Friday", "FREQ=WEEKLY;BYDAY=FR", "2026-12-11"),
        ("every weekday", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "2026-12-11"),
        ("every 3 months", "FREQ=MONTHLY;INTERVAL=3", "2026-12-11"),
        ("every other week", "FREQ=WEEKLY;INTERVAL=2", "2026-12-11"),
        ("every day", "FREQ=DAILY", "2026-12-11"),
        ("water the plants daily", "FREQ=DAILY", "2026-12-11"),
    ],
)
def test_repeat_rules(text: str, rule: str, next_date: str):
    got = find_repeats(text, FRIDAY)
    assert [(r.rule, r.next) for r in got] == [(rule, next_date)]


def test_an_adverb_inside_a_title_is_not_a_repeat():
    assert find_repeats("finish the yearly tax filing", FRIDAY) == []
