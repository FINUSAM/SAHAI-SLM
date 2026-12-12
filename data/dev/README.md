# Development cases

Each `.jsonl` file has one JSON object per line. Each is one worked example against a seed tree
in `data/seed_trees/`.

| File | Cases |
| --- | --- |
| `starter_cases.jsonl` | c01 to c20, from the starter kit, against the demo tree |
| `m0_cases.jsonl` | 31 cases written by hand in M0: c21 to c43 (demo tree), e01 (empty tree), s01 to s07 (shop owner tree) |
| `m1_cases.jsonl` | 81 cases written by hand in M1 against the busy tree (184 nodes): b01 to b88. b61 to b85 paraphrase the titles, so keyword search alone cannot find the answer |

| Field | Meaning |
| --- | --- |
| `id`, `case_type` | Case name and the case type from the evaluation table in the spec (the names are in `eval/case_types.py`) |
| `tree` | The seed tree the case runs against, for example `demo_tree` |
| `now`, `tz` | The moment the user spoke. All dates are resolved from this |
| `input` | The text as the recognizer would write it |
| `rules_hints` | What the rules module should produce: resolved dates, repeat rules, name matches, contexts. Use these to test the rules module. A date hint holds only what was said, so no default time is added. A name hint is a whole title, name or alias, never part of a title |
| `expected` | The correct proposal, valid against `contracts/proposal.schema.json`, using stored IDs |
| `scoring_note` | What is judged by hand, or why the answer is what it is |
| `review` | Optional. Marks a judgement call the owner should read, and says what to decide |
| `candidates` | Optional. A fixed list of node and person IDs to give the placer in place of real retrieval. Needed for "right parent missing" cases |
| `previous`, `answers` | Optional. The previous proposal and the user's answers, keyed by the item's `ref`. Needed for clarification-round cases |

Scoring compares structure: intent, number of items, action, type, parent, target, bucket,
dates, people and repeat. Titles, outcomes, notes and question wording are judged by hand.

Every case is checked by `make check-cases`: the case and its expected output are valid against
the schemas, every ID exists in the tree, every `source_span` appears in the input, type rules
hold, and every date matches a rules hint. In `remind_at` and `follow_up_at`, a date-only hint
appears with the 09:00 default added.

The 132 cases cover all 32 case types in the spec's evaluation table; `docs/coverage.md` lists
which case tests which type. `docs/case_review.md` shows every case in readable form, with the
judgement calls first.

Retrieval is measured on the same cases (`make eval-retrieval`). On the small trees retrieval
offers nearly every node, so only the busy tree's cases test it.

Stray Malayalam words appear in one case (c30). Full Malayalam-English mixing is out of scope
at launch.

These cases are the start of the development set. They are not the golden set.
