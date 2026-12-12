from datetime import datetime

from core.types import Context, KnownName
from modules.rules.default import DefaultRules

NOW = datetime.fromisoformat("2026-12-11T23:30:00+05:30")
NAMES = [
    KnownName(id="P7", kind="node", name="one-to-one with Faiz", aliases=[]),
    KnownName(id="PE1", kind="person", name="Faiz", aliases=[]),
    KnownName(id="S1", kind="node", name="Bank", aliases=["the bank"]),
]
CONTEXTS = [Context(name="calls", aliases=["call", "phone"])]


def test_dates_are_counted_in_the_users_time_zone():
    # 23:30 in Kolkata is still 11 December; in UTC it is 18:00 the same day,
    # but in Tokyo it is already 12 December.
    assert (
        DefaultRules().hints("tomorrow", [], [], NOW, "Asia/Kolkata").dates[0].value == "2026-12-12"
    )
    assert (
        DefaultRules().hints("tomorrow", [], [], NOW, "Asia/Tokyo").dates[0].value == "2026-12-13"
    )


def test_a_date_inside_a_repeat_belongs_to_the_repeat():
    hints = DefaultRules().hints("gym every Monday", [], [], NOW, "Asia/Kolkata")
    assert hints.dates == []
    assert hints.repeats[0].rule == "FREQ=WEEKLY;BYDAY=MO"


def test_a_person_inside_a_title_is_still_found():
    hints = DefaultRules().hints("prepare the one-to-one with Faiz", NAMES, [], NOW, "Asia/Kolkata")
    assert {n.id for n in hints.names} == {"P7", "PE1"}


def test_contexts_come_from_trigger_words():
    hints = DefaultRules().hints("call the bank", NAMES, CONTEXTS, NOW, "Asia/Kolkata")
    assert [(c.text, c.context) for c in hints.contexts] == [("call", "calls")]
    assert [n.id for n in hints.names] == ["S1"]


def test_time_only_is_left_out_unless_true():
    hints = DefaultRules().hints("Monday and 5 pm", [], [], NOW, "Asia/Kolkata")
    assert [d.time_only for d in hints.dates] == [None, True]
