# Changes made in this repo after the export

The spec was exported from the living doc on 12 Dec 2026. The starter kit had contradictions and
gaps between its documents. This file lists every edit made to fix them, so each one can be
carried back into the living doc. The spec says the living doc wins, so an edit that is not
carried back will be lost at the next export.

Rules marked **(proposed)** in the documents are defaults the owner has not confirmed yet.

## 12 Dec 2026: contradictions and gaps

### Data model

| # | Problem | Fix | Files |
| --- | --- | --- | --- |
| a | The demo tree gives the Inbox the type `inbox`, which the spec and schema did not list | `inbox` is a node type for the one fixed Inbox row only. Items never have it | SPEC (tables, notes) |
| b | No `gtd_bucket` was defined for streams or domains, and nothing said when to use `calendar`, `someday_maybe` or `reference` | Domains and streams have none; projects use `project`; tasks use `next_action`, `waiting_for` or `inbox`. The three unused buckets are listed as an open point | SPEC (notes), decision rules 10 and 13 |
| c | `repeat_from` was a column and a decision rule, but not in the contract | New optional item field `repeat_from`: `due` or `completion`. Allowed only with `repeat` | schema, SPEC, decision rules 8 |
| d | The path format was undefined | Titles from the top down to the node itself, joined by " > ". Inbox items start with "Inbox" | SPEC (notes) |
| e | The ID scheme for new nodes was undefined, and the phase 2 example used `S12` for a subtask while the demo tree uses `S` for streams | Prototype scheme: D, P, S, T, ST, PE plus a counter; `IN` for the Inbox. The phase 2 example now uses `ST12`. Final scheme follows Sahai's data model | SPEC (notes, phase 2 example) |
| f | `capture_log` could not replay date resolution and did not store answers or examples | Added `now`, `tz`, `answers`, `examples_used` | SPEC (tables, notes) |
| g | `blocked_by` holds one blocker, and a link between two new items could not be written | One blocker per node; a new link never replaces a stored one (flagged instead). New item field `blocked_by_ref` | schema, SPEC, decision rules 9 |
| h | `DELETE /nodes` was undefined | It sets `dropped`. `?hard=true&confirm=true` removes a node with no children and clears links to it. Dropping a node leaves its descendants' own status alone **(proposed)** | SPEC (API table, notes) |

### Output contract

| # | Problem | Fix | Files |
| --- | --- | --- | --- |
| i | No way to propose a new person | New top-level `new_people` (`ref` person_N, `name`) and item field `waiting_on_ref` | schema, SPEC, decision rules 9 |
| j | The validator had nowhere to put flags | It returns a `CheckedProposal`: the proposal plus flags (`ref`, `code`, `message`). The model's output format is unchanged | SPEC (validation rules, interfaces) |
| k | The contract holds literal dates, but the model must never write one | Resolved dates and repeat rules get labels (T1, R1, …) in the prompt and raw output, mapped back by the pipeline, as candidates are **(proposed, confirmed in M2)** | SPEC (model call, field rules), schema description |
| l | `link_existing` was "move or attach" and conflicted with "no edits in phase 1" | It moves an existing node under the item's parent and changes nothing else. It is the only phase 1 action that touches an existing node. When the user did not ask for the move it is a suggestion, shown unticked | SPEC (field rules), decision rules 5, schema |
| m | The schema required `source_span` only on `create`; the spec's own examples did not match the schema or the demo tree | `source_span` is required on every item that is not suggested and on every `duplicate_of`. `link_existing` requires `is_suggested`. The examples now validate and use demo-tree IDs (D1, P2). "general" was removed from the example notes because the user never said it | schema, SPEC (examples) |
| n | Only `proposal.schema.json` exists | The spec now lists every shared type and says the others are written in M0 | SPEC (interfaces) |

### Rules module and dates

| # | Problem | Fix | Files |
| --- | --- | --- | --- |
| p | The 09:00 default was applied by the rules module in one case and not in others; the rules module cannot know the field | Hints hold only what was said. The validator adds 09:00 in `remind_at` and `follow_up_at`. c15's hint is now `2026-12-14` | SPEC, decision rules 7, c15, dev README |
| q | `RulesEngine.hints` took names as plain strings but had to return IDs | It takes `list[KnownName]`: id, kind, name, aliases | SPEC (interfaces, module table) |
| r | c16 had a name hint for part of a title; other cases with the same kind of phrase had none | Name hints are whole titles, names or aliases only. c16's hint was removed; retrieval finds T88 | SPEC (retrieval), c16, dev README |
| t | "Before Wednesday", a bare "at 11", and comparing a date-only `due` were undefined | "By" and "before" X set `due` to X. Bare hours: 7–11 morning, 12 noon, 1–6 afternoon. A date-only `due` counts as the end of that day. The first two are **(proposed)** | decision rules 7, SPEC (validation rule 7) |

### Decision rules

| # | Problem | Fix | Files |
| --- | --- | --- | --- |
| u | A repeating task with no stream had no rule | Inbox without the repeat, plus a question **(proposed)** | decision rules 8 |
| v | CLAUDE.md said only stream tasks repeat; the decision rules and validator also allow subtasks | CLAUDE.md and the spec's answered question now say tasks and subtasks inside a stream | CLAUDE.md, SPEC (open questions) |
| w | "Create the parent or ask" had no tie-breaker | Create when the user named or described the parent; ask when its type or domain is unclear **(proposed)** | decision rules 4 |
| x | Clarification rounds had no rule | New section 14: refs stay, untouched items stay, answered questions go, unanswered ones are not repeated **(proposed)** | decision rules 14 |
| y | "Vague goes to the Inbox" conflicted with "use the retrieved parent" (c05) | The vague rule wins: no action named means Inbox, even when the area is clear. c05 is unchanged | decision rules 6, c05 note |

### Starter cases

| Case | Change |
| --- | --- |
| c05 | Scoring note says why the first three items go to the Inbox |
| c06 | "general" removed from the notes. The scoring note now allows one more suggested task, not two, because the suggested move of T88 counts towards the limit |
| c15 | Hint for "next Monday" is the date alone |
| c16 | Partial name hint removed; scoring note added |
| READMEs | 20 cases cover 20 of the 24 case types. "Dates and contexts" added to the missing list. Optional case fields `candidates`, `previous` and `answers` documented |

### Found while fixing

| Problem | Fix | Files |
| --- | --- | --- |
| `Validator.check(proposal, text)` could not check dates, IDs or type rules | It also takes `hints`, `candidates` and `now` | SPEC (interfaces) |
| `Store.save(items)` could not save a new person | It also takes `new_people` | SPEC (interfaces) |
| How `source_span` is compared with the input was undefined | The comparison ignores case, punctuation and repeated spaces | SPEC (validation rule 5) |
| The grammar allows only candidate labels, but vague items must go to the Inbox | The Inbox is always offered as a candidate | SPEC (retrieval) |

## 12 Dec 2026: the owner's answers

Recorded under the open questions in the spec and in section 13 of the decision rules. The
contract, the body of the spec, the rules and the cases were updated for them in M0 (next
section).

| Question | Answer |
| --- | --- |
| Marking done, rescheduling, handing over | Fully in phase 1: contract, `edit_log`, rules and cases in M0. Other voice edits stay in phase 2 |
| Task directly under a domain | Never. Always a project or a stream, with the Inbox for items that can't be filed yet. c20 is unchanged |
| Appointments | New `starts_at` field, with the `calendar` bucket |
| Partly done | The item stays open; the user's words go into its notes |
| Sahai's data model | The spec is the model. No deeper nesting. The prototype uses its own IDs |
| Seed trees | Invented trees only for now; the owner's real structure comes later |
| Contexts | Starter list: calls, computer, errands, home, office, with trigger words, stored per tree |
| New stream | No extra confirmation |
| Correction addressed to the assistant | New intent `feedback`; reported, nothing saved |
| Languages | English; stray Malayalam words are noise; multilingual embedding model |
| Where it runs | The owner's laptop, plain Python; Docker later |
| Checking hand-written dev cases | Automatic check on every case; the owner reads judgement calls and a sample |
| Rules marked (proposed) | All accepted for M0; the marks stay so they can still be changed |

## 12 Dec 2026: M0

### The owner's answers, written into the documents

| Change | Files |
| --- | --- |
| Intent `feedback`. Actions `complete`, `reschedule`, `hand_over`, `add_note`, each with `target_id`. Field `starts_at` | contract; SPEC (scope, intents, output contract, "Updates to existing items") |
| New section 15, "Updates to existing items": marking done, partly done, rescheduling, handing over, add and update together | decision rules |
| New section 16, "Contexts": the starter list and how a trigger word sets a context | decision rules; SPEC |
| Section 1 rewritten for five intents. An input that adds and updates is `update` | decision rules |
| A new stream needs no confirmation | decision rules 3 |
| Tables `edit_log`, `contexts` and `meta` (the tree's time zone) | SPEC (data model) |
| Scheduler kind `start`, for `starts_at` | SPEC (interfaces) |
| Evaluation table: 24 case types become 32. Two metrics for updates | SPEC (evaluation) |
| Phase 2 keeps only the voice edits that are not in phase 1 | SPEC (phase 2) |

### New rules marked (proposed)

The owner accepted all proposed rules for M0. These three were written after that answer, so
they are listed here to be read.

| Rule | Where |
| --- | --- |
| A day or time with no "remind me", "by" or "follow up" goes in `starts_at` ("call the bank Monday at 11") | decision rules 7 |
| Bucket order: `waiting_for` when the item waits on a person; else `calendar` when it has `starts_at`; else `inbox` in the Inbox; else `next_action` | decision rules 10 |
| Reschedule changes the field the user names; if none is named, the time field the item already has; otherwise the wording table decides, or the engine asks | decision rules 15 |

### Interfaces and code structure

| Change | Why |
| --- | --- |
| `Store` gains `tz`, `load_seed`, `get_node`, `add_node`, `update_node`, `drop_node`, `delete_node`, `people`, `contexts`, `edits` | `/tree` and `/nodes` need them; the spec's interface had only search and save |
| `RulesEngine.hints` also takes the tree's `contexts` | Contexts are stored per tree |
| New file `core/tree_rules.py`: what may sit under what, what can be done, what can repeat | One copy of the type rules, for manual edits now and the validator in M2 |
| New file `modules/store/tree_ops.py` | Both stores apply the same checks, so the stand-in cannot drift from the real store |
| New contracts beside the proposal: node, person, context, known name, hints, candidates, checked proposal, capture record, seed tree, dev case | "Shared types are defined once as JSON Schema" |
| `make setup`, `make coverage`, `make review` beside the three commands the spec names | Environment check; generated documents |
| uv is required | The Python that ships with macOS cannot load SQLite extensions |

### Data

| Change | Files |
| --- | --- |
| Demo tree: contexts added; T40 has a reminder; T51 has a due date; new T52 "Get firewall approval from Mr X", waiting on PE7 | `demo_tree.json` |
| New invented trees: empty (Inbox only) and shop owner (37 nodes, Asia/Dubai) | `data/seed_trees/` |
| 31 new cases; 51 in all over 32 case types. Seven carry a `review` note for the owner | `m0_cases.jsonl`, `docs/case_review.md` |
| c19 is now a real `complete` action on T60, case type "Mark done" | `starter_cases.jsonl` |
| Every case has a `contexts` list in its hints. c11 sets the `calls` context. c13's hint is marked time-only | `starter_cases.jsonl` |

### Left for later milestones, on purpose

| What | When |
| --- | --- |
| Marking a repeating task done by hand is refused, because working out the next date is the rules module's job | M2 |
| Store search, saving a reviewed proposal, the capture log | M1 and M3. The tables exist; the methods say which milestone |
| A large seed tree of hundreds of nodes | M1, when search needs it |
| Docker Compose | After there is a model and a page to package |

## Still open

- When to use the `someday_maybe` and `reference` buckets.
- What counts as "fits no existing domain" for a new domain.
- What to do when the user says a stream is done (decision rules 13).
- Who checks the golden set and the 5% spot-check samples.
- The spec's later questions: day planning, base model, target phone, cloud LLM and budget,
  which chats to export.
