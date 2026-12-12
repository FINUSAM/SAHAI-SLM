from datetime import datetime

import pytest

from modules.scheduler.fake import FakeScheduler

AT = datetime.fromisoformat("2026-12-14T09:00:00+05:30")


def test_remembers_and_cancels():
    scheduler = FakeScheduler()
    scheduler.schedule("T1", AT, "remind")
    scheduler.schedule("T1", AT, "due")
    scheduler.schedule("T2", AT, "start")
    scheduler.cancel("T1")
    assert scheduler.scheduled == [("T2", AT, "start")]


def test_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        FakeScheduler().schedule("T1", AT, "nudge")
