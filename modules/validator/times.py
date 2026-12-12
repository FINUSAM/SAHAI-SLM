"""Date checks (spec, validation rules 6 and 7): every date is one the rules module resolved,
none is in the past, and a reminder is not after the deadline.

Dates are local ISO strings ("2026-12-14" or "2026-12-14T09:00") in the user's time zone.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from core.types import Hints, Item, Node

DEFAULT_TIME = "09:00"  # a reminder or follow-up said without a time
NEEDS_A_TIME = ("remind_at", "follow_up_at")


def has_time(value: str) -> bool:
    return "T" in value


def resolved_values(hints: Hints) -> set[str]:
    """Every date the rules module produced: said dates and the next date of each repeat."""
    return {d.value for d in hints.dates} | {r.next for r in hints.repeats}


def time_only_values(hints: Hints) -> set[str]:
    return {d.value for d in hints.dates if d.time_only}


def with_default_time(field: str, value: str) -> str:
    if field in NEEDS_A_TIME and not has_time(value):
        return f"{value}T{DEFAULT_TIME}"
    return value


def on_targets_day(value: str, field: str, target: Node | None) -> str:
    """A time said alone ("move it to 2 p.m.") keeps the day the target already has."""
    own = getattr(target, field, None) if target else None
    if not own:
        return value
    return f"{own[:10]}T{value.split('T')[1]}"


def accepted_value(
    field: str, value: str, hints: Hints, action: str, target: Node | None
) -> str | None:
    """The value to keep in `field`, or None when no resolved date leads to `value`.

    The model may give a resolved date as it is, or already in its final form: with the 09:00
    default for a reminder or follow-up, or, for a time said alone in a reschedule, on the
    target's own day. Either way the final form is returned.
    """
    for resolved in sorted(resolved_values(hints)):
        final = resolved
        if action == "reschedule" and resolved in time_only_values(hints):
            final = on_targets_day(resolved, field, target)
        final = with_default_time(field, final)
        if value in (resolved, final):
            return final
    return None


def is_past(value: str, now: datetime, tz: str) -> bool:
    local_now = now.astimezone(ZoneInfo(tz))
    if has_time(value):
        return value < local_now.strftime("%Y-%m-%dT%H:%M")
    return value < local_now.strftime("%Y-%m-%d")


def remind_after_due(item: Item) -> bool:
    """A due date with no time counts as the end of that day."""
    if not item.remind_at or not item.due:
        return False
    due = item.due if has_time(item.due) else f"{item.due}T23:59"
    return item.remind_at > due
