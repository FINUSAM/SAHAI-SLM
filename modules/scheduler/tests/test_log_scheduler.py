from datetime import datetime

import pytest

from modules.scheduler.log_scheduler import LogScheduler

AT = datetime.fromisoformat("2026-12-14T09:00:00+05:30")
LATER = datetime.fromisoformat("2026-12-15T09:00:00+05:30")


def test_pending_survives_a_restart_and_honours_cancel(tmp_path):
    path = tmp_path / "schedule.jsonl"
    first = LogScheduler(str(path))
    first.schedule("T1", LATER, "remind")
    first.schedule("T2", AT, "due")
    first.cancel("T1")
    first.schedule("T1", LATER, "follow_up")  # scheduled again after the cancel
    assert LogScheduler(str(path)).pending() == [("T2", AT, "due"), ("T1", LATER, "follow_up")]
    assert len(path.read_text().splitlines()) == 4  # nothing is rewritten, only appended


def test_refuses_an_unknown_kind_or_a_time_with_no_zone(tmp_path):
    scheduler = LogScheduler(str(tmp_path / "s.jsonl"))
    with pytest.raises(ValueError):
        scheduler.schedule("T1", AT, "alarm")
    with pytest.raises(ValueError):
        scheduler.schedule("T1", AT.replace(tzinfo=None), "remind")
    assert scheduler.pending() == []
