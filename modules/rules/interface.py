"""The rules pre-pass: plain code that resolves what needs no model.

It turns time phrases into exact dates in the user's time zone, repeat phrases into repeat
rules, trigger words into contexts, and whole titles, names and aliases into IDs. The model
only attaches these values; it never writes a date or a repeat rule itself.
"""

from datetime import date, datetime
from typing import Protocol

from core.types import Context, Hints, KnownName


class RulesEngine(Protocol):
    def hints(
        self,
        text: str,
        known_names: list[KnownName],
        contexts: list[Context],
        now: datetime,
        tz: str,
    ) -> Hints:
        """What can be resolved from `text` said at `now` in time zone `tz`."""
        ...

    def next_due(self, rule: str, repeat_from: str | None, due: str | None, today: date) -> str:
        """The next `due` of a repeating task that was just done: counted from its due date,
        or from `today` when `repeat_from` is "completion". Keeps the time of day."""
        ...
