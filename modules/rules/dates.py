"""Time phrases to exact local dates and times.

Plain patterns, no date library, so the Dart port can behave exactly the same. Each phrase
found becomes one DateHint: the words as said, and the value as local ISO text ("2026-12-14"
or "2026-12-14T11:00"). A time with no day becomes today at that time, marked time_only.

What is understood:
  today, tonight, tomorrow, the day after tomorrow
  a weekday ("Monday", "next Monday", "this Monday", "coming Monday"): the first one after today
  a month and day ("January 25", "25 January", "25th of January"): the next one from today
  a day of the month alone ("the 20th", "by 22nd", "12th morning", "Saturday the 27th"): the
    next one from today. It needs the "st/nd/rd/th", and a counted word after it ("the 2nd
    floor", "the 3rd instalment") makes it a count, not a date
  the end of the month, the end of January, the end of the week
  in 3 days, in 2 weeks
  any of the above followed by "at 11", "at 4 p.m.", "at 10:30", "at noon", or by "5 p.m."
    without "at"
  a time alone: "5 pm", "2 p.m.", "10:30", "at 11", "noon"

An hour with no a.m. or p.m. is read as 7 to 11 in the morning, 12 as noon, 1 to 6 in the
afternoon (decision rules 7), except with "tonight", where 1 to 11 is the evening. Leading
"on", "by", "before" and "at" are not part of the words.
Anything else ("next week", "sometime soon") gives no hint, so no date can be set from it.
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]  # fmt: skip
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10}  # fmt: skip

# Words that make "the 2nd" a count, not a day: "the 2nd floor", "the 3rd instalment".
COUNTED = ["floor", "instal+ment", "item", "class", "standard", "std", "grade", "year", "time",
           "place", "row", "page", "batch", "edition", "anniversary", "birthday", "round",
           "attempt", "sem(?:ester)?", "chapter", "question", "test", "period", "hour",
           "lesson", "unit", "rank", "position", "level", "phase", "step", "week", "month",
           "day", "one", "copy", "draft", "version", "point", "slide", "reminder", "call",
           "visit", "dose", "match", "game", "ward", "cross", "street", "main",
           "block"]  # fmt: skip

_WD = "|".join(WEEKDAYS)
_MON = "|".join(MONTHS)
_ORD = r"(\d{1,2})(?:st|nd|rd|th)?"
_NUM = r"(\d+|" + "|".join(NUMBER_WORDS) + r")"
_MERIDIEM = r"(a\.?\s?m\.?|p\.?\s?m\.?)"
_CLOCK = r"(\d{1,2})(?:[:.](\d{2}))?"

# A time after a day: "at 11", "at 4 p.m.", "at 10:30", "at noon"; and without "at" when
# a.m. or p.m. is said: "Saturday 5 p.m.".
_AT_TIME = (rf"(?:\s+at\s+(?:(noon)|{_CLOCK}(?:\s*{_MERIDIEM})?)"
            rf"|\s+(){_CLOCK}\s*{_MERIDIEM}(?!\w))")
# A time alone needs a.m./p.m., minutes, "noon", or a leading "at".
_TIME_ALONE = re.compile(rf"\b(at\s+)?(?:(noon)|{_CLOCK}(?:\s*{_MERIDIEM})?)(?!\w)", re.IGNORECASE)

_TIME_TONIGHT = re.compile(rf"\b(?:at\s+)?{_CLOCK}(?:\s*{_MERIDIEM})?\s+tonight\b", re.I)

_DAY_PATTERNS = [
    ("relative", re.compile(
        r"\b(today|tonight|tomorrow|(?:the\s+)?day\s+after\s+tomorrow)\b", re.I)),
    ("weekday", re.compile(rf"\b(?:(next|this|coming)\s+)?({_WD})\b", re.I)),
    ("month_day", re.compile(rf"\b({_MON})\s+{_ORD}\b", re.I)),
    ("day_month", re.compile(rf"\b{_ORD}\s+(?:of\s+)?({_MON})\b", re.I)),
    ("end_of", re.compile(
        rf"\b(?:the\s+)?end\s+of\s+"
        rf"(?:(the\s+month|this\s+month|the\s+week|this\s+week)|({_MON}))\b", re.I)),
    ("in_n", re.compile(rf"\bin\s+{_NUM}\s+(days?|weeks?)\b", re.I)),
    ("day_alone", re.compile(
        r"\b(?:(?:on|by|before|till|until|from|the)\s+)*(?P<phrase>(?:the\s+)?"
        r"(\d{1,2})(?:st|nd|rd|th))\b(?!\s+(?:" + "|".join(COUNTED) + r")s?\b)",
        re.I)),
    ("weekday_day", re.compile(rf"\b(?:{_WD})\s+(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)\b", re.I)),
]  # fmt: skip


@dataclass
class Found:
    start: int
    end: int
    value: str
    time_only: bool = False


def find_dates(text: str, today: date) -> list[Found]:
    """Every date phrase in `text`, left to right, without overlaps."""
    found: list[Found] = []
    for kind, pattern in _DAY_PATTERNS:
        for m in pattern.finditer(text):
            day = _resolve_day(kind, m, today)
            if day is None:
                continue
            end, clock = m.end(), None
            at = re.compile(_AT_TIME, re.I).match(text, m.end())
            if at:
                noon, hour, minute, meridiem = at.group(1, 2, 3, 4) if at.group(5) is None \
                    else (None, *at.group(6, 7, 8))  # fmt: skip
                evening = kind == "relative" and m.group(1).lower() == "tonight"
                clock = _clock(noon, hour, minute, meridiem, after_at=True, evening=evening)
                if clock:
                    end = at.end()
            value = day.isoformat() + (f"T{clock}" if clock else "")
            start = m.start("phrase") if "phrase" in pattern.groupindex else m.start()
            found.append(Found(start, end, value))
    for m in _TIME_TONIGHT.finditer(text):  # "at 8 tonight": the evening of today
        clock = _clock(None, m.group(1), m.group(2), m.group(3), after_at=True, evening=True)
        if clock:
            found.append(Found(m.start(1), m.end(), f"{today.isoformat()}T{clock}"))
    for m in _TIME_ALONE.finditer(text):
        at, noon, hour, minute, meridiem = m.groups()
        clock = _clock(noon, hour, minute, meridiem, after_at=bool(at))
        if clock:
            start = m.start(2) if noon else m.start(3)  # "at 5 pm" is said as "5 pm"
            found.append(Found(start, m.end(), f"{today.isoformat()}T{clock}", time_only=True))
    return _without_overlaps(found)


def _resolve_day(kind: str, m: re.Match, today: date) -> date | None:
    if kind == "relative":
        word = m.group(1).lower()
        if word in ("today", "tonight"):
            return today
        if word == "tomorrow":
            return today + timedelta(days=1)
        return today + timedelta(days=2)  # the day after tomorrow
    if kind == "weekday":
        wanted = WEEKDAYS.index(m.group(2).lower())
        ahead = (wanted - today.weekday()) % 7 or 7  # always after today
        return today + timedelta(days=ahead)
    if kind == "month_day":
        return _next_month_day(today, MONTHS.index(m.group(1).lower()) + 1, int(m.group(2)))
    if kind == "day_month":
        return _next_month_day(today, MONTHS.index(m.group(2).lower()) + 1, int(m.group(1)))
    if kind == "end_of":
        if m.group(2):
            month = MONTHS.index(m.group(2).lower()) + 1
            year = today.year if month >= today.month else today.year + 1
            return date(year, month, calendar.monthrange(year, month)[1])
        if "week" in m.group(1).lower():
            return today + timedelta(days=(6 - today.weekday()))  # Sunday
        return date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    if kind == "day_alone":
        return _next_day_of_month(today, int(m.group(2)))
    if kind == "weekday_day":  # "Saturday the 27th": the 27th decides
        return _next_day_of_month(today, int(m.group(1)))
    if kind == "in_n":
        count = _number(m.group(1))
        days = count * (7 if m.group(2).lower().startswith("week") else 1)
        return today + timedelta(days=days)
    return None


def _next_month_day(today: date, month: int, day: int) -> date | None:
    for year in (today.year, today.year + 1):
        if day <= calendar.monthrange(year, month)[1]:
            candidate = date(year, month, day)
            if candidate >= today:
                return candidate
    return None


def _next_day_of_month(today: date, day: int) -> date | None:
    """The first date on or after today that falls on this day of the month."""
    year, month = today.year, today.month
    for _ in range(3):  # the 31st may skip a short month
        if day <= calendar.monthrange(year, month)[1] and date(year, month, day) >= today:
            return date(year, month, day)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return None


def _clock(noon, hour, minute, meridiem, after_at: bool, evening: bool = False) -> str | None:
    if noon:
        return "12:00"
    h, mins = int(hour), int(minute or 0)
    if mins > 59:
        return None
    if meridiem:
        if not 1 <= h <= 12:
            return None
        pm = meridiem.lower().startswith("p")
        h = (h % 12) + (12 if pm else 0)
    elif minute is None and not after_at:
        return None
    elif 1 <= h <= (11 if evening else 6):
        h += 12  # 1 to 6 with no a.m. or p.m. is the afternoon; "tonight" makes 1 to 11 evening
    if not 0 <= h <= 23:
        return None
    return f"{h:02d}:{mins:02d}"


def _number(word: str) -> int:
    return int(word) if word.isdigit() else NUMBER_WORDS[word.lower()]


def _without_overlaps(found: list[Found]) -> list[Found]:
    """Keep the longest phrase where two overlap; then sort left to right."""
    kept: list[Found] = []
    for f in sorted(found, key=lambda f: (-(f.end - f.start), f.start)):
        if all(f.end <= k.start or f.start >= k.end for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: f.start)
