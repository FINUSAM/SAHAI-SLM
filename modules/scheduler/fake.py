"""A stand-in scheduler: it only remembers what it was asked to do, so tests can look."""

from datetime import datetime

from modules.scheduler.interface import KINDS


class FakeScheduler:
    def __init__(self):
        self.scheduled: list[tuple[str, datetime, str]] = []

    def schedule(self, node_id: str, at: datetime, kind: str) -> None:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}, not {kind!r}")
        self.scheduled.append((node_id, at, kind))

    def cancel(self, node_id: str) -> None:
        self.scheduled = [entry for entry in self.scheduled if entry[0] != node_id]

    def pending(self) -> list[tuple[str, datetime, str]]:
        return sorted(self.scheduled, key=lambda entry: entry[1])
