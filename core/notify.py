"""Which notifications a saved node needs. Plain data in, plain data out; used by the pipeline.

Each time field of an open node becomes one notification. Stored times are local to the
user's time zone; a date with no time ("due Friday") is notified at 09:00 that day, the same
default a reminder said without a time gets (decision rules 7).
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from core.types import Node

KIND_OF_FIELD = {"remind_at": "remind", "follow_up_at": "follow_up", "due": "due",
                 "starts_at": "start"}  # fmt: skip
DATE_ONLY_TIME = "09:00"


def notification_times(node: Node, tz: str) -> list[tuple[datetime, str]]:
    """(time, kind) for each time field of `node`, or none when it is not open."""
    if node.status != "open":
        return []
    out = []
    for field, kind in KIND_OF_FIELD.items():
        value = getattr(node, field)
        if value:
            local = value if "T" in value else f"{value}T{DATE_ONLY_TIME}"
            out.append((datetime.fromisoformat(local).replace(tzinfo=ZoneInfo(tz)), kind))
    return out
