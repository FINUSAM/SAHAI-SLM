from datetime import datetime

from core.types import DateHint, Hints, no_hints
from modules.rules.fake import FakeRules

NOW = datetime.fromisoformat("2026-12-11T10:00:00+05:30")


def test_replays_the_hints_it_was_given():
    hints = Hints(dates=[DateHint("Monday", "2026-12-14")], repeats=[], names=[], contexts=[])
    rules = FakeRules({"call the bank on Monday": hints})
    assert rules.hints("call the bank on Monday", [], [], NOW, "Asia/Kolkata") == hints
    assert rules.hints("anything else", [], [], NOW, "Asia/Kolkata") == no_hints()


def test_reads_hints_from_the_dev_cases():
    rules = FakeRules.from_case_files("data/dev")
    got = rules.hints(
        "pay the credit card bill every month on the 5th", [], [], NOW, "Asia/Kolkata"
    )
    assert got.repeats[0].rule == "FREQ=MONTHLY;BYMONTHDAY=5"
    assert got.repeats[0].next == "2027-01-05"
