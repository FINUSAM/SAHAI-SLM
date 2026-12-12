# Starter cases

`starter_cases.jsonl` has one JSON object per line. Each is one worked example against
`data/seed_trees/demo_tree.json`.

| Field | Meaning |
| --- | --- |
| `id`, `case_type` | Case name and the case type from the evaluation table in the spec |
| `now`, `tz` | The moment the user spoke. All dates are resolved from this |
| `input` | The text as the recognizer would write it |
| `rules_hints` | What the rules module should produce: resolved dates, repeat rules, name matches. Use these to test the rules module. A date hint holds only what was said, so no default time is added. A name hint is a whole title, name or alias, never part of a title |
| `expected` | The correct proposal, valid against `contracts/proposal.schema.json`, using stored IDs |
| `scoring_note` | What is judged by hand, or why the answer is what it is |
| `candidates` | Optional. A fixed list of node and person IDs to give the placer in place of real retrieval. Needed for "right parent missing" cases |
| `previous`, `answers` | Optional. The previous proposal and the user's answers, keyed by the item's `ref`. Needed for clarification-round cases |

Scoring compares structure: intent, number of items, action, type, parent, bucket, dates,
people and repeat. Titles, outcomes, notes and question wording are judged by hand.

Every case was checked by script: the expected output is valid against the schema, every ID
exists in the tree, every `source_span` appears in the input, type rules hold, and every date
matches a rules hint. In `remind_at` and `follow_up_at`, a date-only hint appears with the 09:00
default added.

The 20 cases cover 20 of the 24 case types in the spec's evaluation table. Not covered yet, add
them in M0:

- New domain.
- Dates and contexts. This one waits for the owner's list of contexts.
- Right parent missing from the retrieved candidates.
- Clarification round (previous proposal + answer).
- Inputs with two different manglings of the same name.
- Malayalam-English mixed input, if it is in scope.

These 20 cases are a starting point for the development set. They are not the golden set.
