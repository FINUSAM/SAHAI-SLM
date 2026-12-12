# rules

Plain code that resolves what needs no model: time phrases to exact dates in the user's time
zone, repeat phrases to repeat rules, trigger words to contexts, and whole titles, names and
aliases to IDs. The model only attaches these values. It never writes a date itself.

| File | What it is |
| --- | --- |
| `interface.py` | The `RulesEngine` protocol |
| `fake.py` | The stand-in: replays hints written down beforehand, such as the `rules_hints` of the dev cases |

The real engine is built in M2. The `rules_hints` in `data/dev/*.jsonl` are its test data: they
say what it must produce for each input.
