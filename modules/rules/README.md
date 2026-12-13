# rules

Plain code that resolves what needs no model: time phrases to exact dates in the user's time
zone, repeat phrases to repeat rules, trigger words to contexts, and whole titles, names and
aliases to IDs. The model only attaches these values. It never writes a date itself.

| File | What it is |
| --- | --- |
| `interface.py` | The `RulesEngine` protocol |
| `default.py` | The real engine: runs the three finders below and returns `Hints` |
| `dates.py` | Day and time phrases: today, tomorrow, weekdays (always the next one after today), "12 December", "the 20th of December", end of the month or week, "in 3 days", each with an optional "at 11" / "at 4 p.m."; a time said alone is marked `time_only` |
| `repeats.py` | The next due date of a repeating task once it is done (`next_due`, M3). And the phrases: "every Monday and Thursday", "every month on the 5th", "the 12th of every month", "every 3 months", "every other week", "daily" (not inside a title: "yearly tax filing") |
| `matching.py` | Whole-word, case-insensitive phrase matching; the longest match wins and matches never overlap |
| `fake.py` | The stand-in: replays hints written down beforehand, such as the `rules_hints` of the dev cases |

No date library is used. The patterns are short, and the Dart port must give exactly the same
dates, which is easiest to guarantee with the same patterns. Things it does on purpose:

- A weekday is the next one strictly after today: on a Friday, "Friday" is next week's.
- A date with no year is the next one on or after today.
- An hour with no a.m. or p.m. reads 7 to 11 as morning, 12 as noon, 1 to 6 as afternoon
  (decision rules 7).
- "On", "by", "before" and "at" in front of a date are not part of its text.
- A date inside a repeat phrase belongs to the repeat and gives no separate date.
- Names of nodes and of people are matched separately, so a person inside a longer title
  ("one-to-one with Faiz") is still found.

`eval/tests/test_rules_match_cases.py` checks that the engine gives exactly the `rules_hints`
written in every dev case.
