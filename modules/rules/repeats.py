"""Repeat phrases to iCalendar repeat rules (RRULE text) and the first date they fall on.

What is understood:
  every day, daily, every weekday
  every Monday, every Monday and Thursday
  every week, weekly, every month, monthly, every year, yearly, annually
  every 2 days, every other week, every 3 months, every six months
  every month on the 5th, on the 5th of every month, the 5th of every month

The first date is the first day on or after today that the rule allows. A rule with no day
("every 3 months") starts today (decision rules 8).
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from modules.rules.dates import NUMBER_WORDS, WEEKDAYS

RRULE_DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
UNITS = {"day": "DAILY", "week": "WEEKLY", "month": "MONTHLY", "year": "YEARLY"}
_WD = "|".join(WEEKDAYS)
_N = r"(\d+|other|" + "|".join(NUMBER_WORDS) + r")"
_ORD = r"(\d{1,2})(?:st|nd|rd|th)"

_PATTERNS = [
    ("month_day", re.compile(rf"\bevery\s+month\s+on\s+the\s+{_ORD}\b", re.I)),
    ("month_day", re.compile(rf"\b(?:the\s+)?{_ORD}\s+of\s+every\s+month\b", re.I)),
    (
        "weekdays",
        re.compile(rf"\bevery\s+((?:{_WD})(?:\s*(?:,|and|,\s*and)\s*(?:{_WD}))*)\b", re.I),
    ),
    ("weekday_mf", re.compile(r"\bevery\s+weekday\b", re.I)),
    ("interval", re.compile(rf"\bevery\s+{_N}\s+(day|week|month|year)s?\b", re.I)),
    ("unit", re.compile(r"\bevery\s+(day|week|month|year)\b", re.I)),
    # "pay rent monthly", but not "the weekly status report": the word must end the phrase.
    (
        "adverb",
        re.compile(
            r"\b(daily|weekly|monthly|yearly|annually)\b(?=\s*(?:$|[,.;!?]|and\b|on\b|from\b"
            r"|starting\b|at\b|in\b|before\b|after\b|till\b|until\b))",
            re.I,
        ),
    ),
]
_ADVERBS = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY", "yearly": "YEARLY",
            "annually": "YEARLY"}  # fmt: skip


@dataclass
class Found:
    start: int
    end: int
    rule: str
    next: str  # ISO date


def find_repeats(text: str, today: date) -> list[Found]:
    found: list[Found] = []
    for kind, pattern in _PATTERNS:
        for m in pattern.finditer(text):
            rule, first = _rule(kind, m, today)
            found.append(Found(m.start(), m.end(), rule, first.isoformat()))
    kept: list[Found] = []
    for f in sorted(found, key=lambda f: (-(f.end - f.start), f.start)):  # longest wins
        if all(f.end <= k.start or f.start >= k.end for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: f.start)


def _rule(kind: str, m: re.Match, today: date) -> tuple[str, date]:
    if kind == "month_day":
        day = int(m.group(1))
        return f"FREQ=MONTHLY;BYMONTHDAY={day}", _next_month_day(today, day)
    if kind == "weekdays":
        days = [WEEKDAYS.index(w.lower()) for w in re.findall(rf"{_WD}", m.group(1), re.I)]
        return _weekly(sorted(set(days)), today)
    if kind == "weekday_mf":
        return _weekly([0, 1, 2, 3, 4], today)
    if kind == "interval":
        word = m.group(1).lower()
        count = 2 if word == "other" else int(word) if word.isdigit() else NUMBER_WORDS[word]
        freq = UNITS[m.group(2).lower()]
        return (f"FREQ={freq};INTERVAL={count}" if count > 1 else f"FREQ={freq}"), today
    if kind == "unit":
        return f"FREQ={UNITS[m.group(1).lower()]}", today
    return f"FREQ={_ADVERBS[m.group(1).lower()]}", today  # adverb


def _weekly(days: list[int], today: date) -> tuple[str, date]:
    rule = "FREQ=WEEKLY;BYDAY=" + ",".join(RRULE_DAYS[d] for d in days)
    first = min(today + timedelta(days=(d - today.weekday()) % 7) for d in days)
    return rule, first


def _next_month_day(today: date, day: int) -> date:
    year, month = today.year, today.month
    while True:
        if day <= calendar.monthrange(year, month)[1] and date(year, month, day) >= today:
            return date(year, month, day)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


# --- the next date after a repeating task is done (M3) ---------------------------------------


def next_due(rule: str, repeat_from: str | None, due: str | None, today: date) -> str:
    """The task's next `due` once it is done (decision rules 8 and 15).

    `repeat_from` "completion" counts from today, the day it was done; otherwise ("due", the
    default) from the current due date, so a bill paid late still falls due on its own day.
    A time of day on the old due date is kept. Raises ValueError for a rule this module did
    not write.
    """
    day, time = (due.split("T", 1) + [None])[:2] if due else (None, None)
    base = date.fromisoformat(day) if day and repeat_from != "completion" else today
    following = next_after(rule, base).isoformat()
    return f"{following}T{time}" if time else following


def next_after(rule: str, base: date) -> date:
    """The first day after `base` that `rule` falls on, stepping from `base`.

    Only the rules `find_repeats` writes are understood: FREQ with INTERVAL, BYDAY (weekly)
    or BYMONTHDAY (monthly).
    """
    parts = dict(p.split("=", 1) for p in rule.split(";") if "=" in p)
    freq, step = parts.get("FREQ"), int(parts.get("INTERVAL", "1"))
    if set(parts) - {"FREQ", "INTERVAL", "BYDAY", "BYMONTHDAY"} or step < 1:
        raise ValueError(f"repeat rule not understood: {rule}")
    if freq == "DAILY":
        return base + timedelta(days=step)
    if freq == "WEEKLY" and "BYDAY" in parts:
        days = {RRULE_DAYS.index(d) for d in parts["BYDAY"].split(",")}
        return next(base + timedelta(days=n) for n in range(1, 8)
                    if (base + timedelta(days=n)).weekday() in days)  # fmt: skip
    if freq == "WEEKLY":
        return base + timedelta(weeks=step)
    if freq == "MONTHLY" and "BYMONTHDAY" in parts:
        return _next_month_day(base + timedelta(days=1), int(parts["BYMONTHDAY"]))
    if freq == "MONTHLY":
        return _add_months(base, step)
    if freq == "YEARLY":
        return _add_months(base, 12 * step)
    raise ValueError(f"repeat rule not understood: {rule}")


def _add_months(day: date, months: int) -> date:
    """The same day `months` later, or the month's last day when it is shorter."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))
