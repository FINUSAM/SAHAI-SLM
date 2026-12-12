# validator

Plain code that checks the placer's proposal before the user sees it, following the
"Validation rules" in `docs/SPEC.md`. It returns a corrected copy of the proposal and flags
saying what it changed and what needs confirmation. It never calls the model.

| File | What it is |
| --- | --- |
| `interface.py` | The `Validator` protocol |
| `default.py` | The real validator |
| `known.py` | What it may look up: the candidates the placer saw, and the proposal itself |
| `times.py` | Date checks: resolved by the rules module, 09:00 default, a time alone keeps the target's day, not in the past, reminder not after the deadline |
| `passthrough.py` | The stand-in: returns the proposal unchanged with no flags |

What it does with each problem:

| Problem | Result | Flag |
| --- | --- | --- |
| Output does not match the contract | The whole text goes to the Inbox | `sent_to_inbox` |
| A new item's parent is unknown or the wrong type | The item goes to the Inbox as a task | `sent_to_inbox` |
| An update's target is unknown, a stream or domain is marked done, its words are not in the input, or a reschedule or hand-over is left with nothing to change | The update is removed and a question is asked instead. Updates change data, so they are never guessed | (the question) |
| A stated item's words are not in the input | It becomes suggested | `marked_suggested` |
| A date the rules module did not resolve, a past time, a reminder after the deadline, a due date on a stream | The date is removed | `date_removed` |
| A repeat outside a stream, or not resolved | The repeat is removed, with the due date that only came with it | `repeat_removed` |
| An unknown person, a blocker loop, a second blocker, an impossible move | The link is not applied | `link_not_applied` |
| A new domain or a new person | Kept | `needs_confirmation` |
| A context not offered, an outcome on a non-project, a bucket the type cannot have | Quietly fixed | none |
| A task's bucket that its other fields contradict | Set by the rule in `docs/decision_rules.md` section 10: `waiting_for`, then `calendar`, then `inbox`, then `next_action`. Only `someday_maybe` and `reference`, which come from the user's wording, are left to the model | none |
| Nothing usable left in a capture | The whole text goes to the Inbox | `sent_to_inbox` |

The IDs it accepts are the candidates the placer was shown (and the Inbox), because the placer
can only name those. `eval/tests/test_validator_accepts_cases.py` checks that every expected
answer in the dev cases passes unchanged.
