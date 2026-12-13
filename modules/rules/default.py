"""The real rules engine: dates, repeats, contexts and exact names, in plain code.

Time phrases are resolved in the user's time zone, from the moment they spoke. Dates said
inside a repeat phrase ("every Sunday") belong to the repeat and give no separate date.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from core.types import (
    Context,
    ContextHint,
    DateHint,
    Hints,
    KnownName,
    NameHint,
    RepeatHint,
)
from modules.rules.dates import find_dates
from modules.rules.matching import find_phrases
from modules.rules.repeats import find_repeats
from modules.rules.repeats import next_due as _next_due


class DefaultRules:
    def hints(
        self,
        text: str,
        known_names: list[KnownName],
        contexts: list[Context],
        now: datetime,
        tz: str,
    ) -> Hints:
        today = now.astimezone(ZoneInfo(tz)).date()
        repeats = find_repeats(text, today)
        dates = [
            d for d in find_dates(text, today)
            if all(d.end <= r.start or d.start >= r.end for r in repeats)
        ]  # fmt: skip
        # Nodes and people are matched separately, so a person named inside a longer title
        # ("one-to-one with Faiz") is still found.
        names = [
            match
            for kind in ("node", "person")
            for match in find_phrases(
                text,
                [(n, k.id) for k in known_names if k.kind == kind for n in [k.name, *k.aliases]],
            )
        ]
        triggers = find_phrases(text, [(a, c.name) for c in contexts for a in c.aliases])
        return Hints(
            dates=[
                DateHint(text=text[d.start : d.end], value=d.value, time_only=d.time_only or None)
                for d in dates
            ],
            repeats=[
                RepeatHint(text=text[r.start : r.end], rule=r.rule, next=r.next) for r in repeats
            ],
            names=_unique(NameHint(text=text[n.start : n.end], id=n.key) for n in names),
            contexts=[ContextHint(text=text[c.start : c.end], context=c.key) for c in triggers],
        )

    def next_due(self, rule: str, repeat_from: str | None, due: str | None, today: date) -> str:
        return _next_due(rule, repeat_from, due, today)


def _unique(hints) -> list:
    """The same words naming the same thing twice (in the input and an answer) count once."""
    seen, kept = set(), []
    for hint in hints:
        key = (hint.text.lower(), hint.id)
        if key not in seen:
            seen.add(key)
            kept.append(hint)
    return kept
