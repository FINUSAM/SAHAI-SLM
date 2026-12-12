# validator

Plain code that checks the placer's proposal before the user sees it: IDs exist, type rules
hold, stated items quote the input, and every date is one the rules module resolved. It returns
the corrected proposal plus flags saying what it changed and what needs confirmation.

| File | What it is |
| --- | --- |
| `interface.py` | The `Validator` protocol |
| `passthrough.py` | The stand-in: returns the proposal unchanged with no flags |

The real validator is built in M2, from the "Validation rules" list in `docs/SPEC.md`. It will
use `core/tree_rules.py` for the type rules. Until then, `eval/check_cases.py` applies the same
kind of checks to the hand-written cases.
