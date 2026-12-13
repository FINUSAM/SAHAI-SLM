"""The prototype's scheduler: every request is a line in a JSON Lines file.

The file is the whole state, so what was scheduled survives a restart. `pending` reads it
back: everything scheduled and not cancelled since. The test page asks the API for it and
shows a browser notification when a time comes. The app replaces this with Android local
notifications.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from modules.scheduler.interface import KINDS


class LogScheduler:
    def __init__(self, path: str):
        self.path = Path(path)

    def schedule(self, node_id: str, at: datetime, kind: str) -> None:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}, not {kind!r}")
        if at.tzinfo is None:
            raise ValueError("a notification time needs its time zone")
        self._write({"event": "schedule", "node_id": node_id, "at": at.isoformat(), "kind": kind})

    def cancel(self, node_id: str) -> None:
        self._write({"event": "cancel", "node_id": node_id})

    def pending(self) -> list[tuple[str, datetime, str]]:
        """Everything scheduled and not cancelled since, soonest first."""
        entries: list[tuple[str, datetime, str]] = []
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                event = json.loads(line)
                if event["event"] == "cancel":
                    entries = [e for e in entries if e[0] != event["node_id"]]
                else:
                    at = datetime.fromisoformat(event["at"])
                    entries.append((event["node_id"], at, event["kind"]))
        return sorted(entries, key=lambda e: e[1])

    def _write(self, event: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        event["logged_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.path.open("a") as log:
            log.write(json.dumps(event) + "\n")
