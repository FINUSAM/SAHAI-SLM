"""The scheduler: turns saved times into notifications. Outside the core, like speech-to-text.

The prototype writes to a log (M3). The app uses Android local notifications.
"""

from datetime import datetime
from typing import Protocol

KINDS = ("remind", "follow_up", "due", "start")


class Scheduler(Protocol):
    def schedule(self, node_id: str, at: datetime, kind: str) -> None:
        """Ask for a notification about `node_id` at `at`. `kind` is one of KINDS."""
        ...

    def cancel(self, node_id: str) -> None:
        """Forget everything scheduled for `node_id`."""
        ...

    def pending(self) -> list[tuple[str, datetime, str]]:
        """Everything scheduled and not cancelled: (node ID, time, kind), soonest first."""
        ...
