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

## 12 Dec 2026: M1

### The owner's answers

| Question | Answer |
| --- | --- |
| More development cases | About 50 by hand, no cloud LLM. 81 were written: 53, then 25 paraphrases once the first 53 proved too easy for keyword search, then 3 for the two rules below |
| What counts as an M1 pass | Every stored ID the expected answer uses is among the candidates: parents, targets, duplicates, links, blockers, people |
| Recently completed | 14 days |
| Embedding model | Compare three, keep the best: multilingual-e5-small |
| Embedding runtime | ONNX Runtime, as on the phone |
| Reaching the model host | huggingface.co allowed in a new cloud environment for this repo; models are downloaded into `models/` and never committed |
| Unused buckets | Only on clear wording ("someday", "for reference"). Decision rules 10 |
| A stream said to be done | Nothing changes; one question asks what was meant. Decision rules 15 |

The owner asked on 12 Dec 2026 that recommended options be taken without asking, and that only
questions that truly need the owner be asked. The last three answers above were taken that way.

### Model choice

Licences read from each model's own page on 12 Dec 2026. Each model is pinned to one revision.

| Model | Licence | Size | Default settings | Vector only | Smaller lists (2/3/4), vector only, no name hints |
| --- | --- | --- | --- | --- | --- |
| multilingual-e5-small | MIT | 470 MB | 78 of 78 | 77 | 76 |
| paraphrase-multilingual-MiniLM-L12-v2 | Apache-2.0 | 470 MB | 78 of 78 | 76 | 74 |
| granite-embedding-97m-multilingual-r2 | Apache-2.0 | 390 MB | 78 of 78 | 76 | 75 |
| no model (keyword search only) | | | 70 of 78 | | |

Counts are the busy-tree cases b01 to b85, before b86 to b88 were added. All three models pass
with the default settings, so the choice rests on the stress columns.

### Design decisions taken in M1

| Change | Why |
| --- | --- |
| Every ancestor of a node kept is offered, not only a task's parent | Without it, 4 to 6 of the 78 busy-tree cases (by model) missed the domain, project or stream a new item belongs in. It adds about 2 candidates per input |
| Vectors are rebuilt lazily: a rename or move clears them, the next retrieval embeds what is missing | One code path for new, renamed, moved and re-modelled nodes. Renaming a project re-embeds it and its 6 descendants in 0.04 s |
| What is embedded for a node: its path, plus its aliases | Aliases carry the names the recognizer mangles |
| Keyword search covers title, aliases and notes, not the path | The path repeats every ancestor's title and drowned the ranking in descendants |
| Rankings merged by reciprocal rank fusion | Vector and keyword scores are not comparable; ranks are |
| Done items keep their `completed_at` in seed trees | So "recently completed" can be tested. The seed-tree schema allows it |

### Interfaces and contracts

| Change | Files |
| --- | --- |
| `Retriever.candidates` also takes `now` | SPEC, `modules/retrieval/interface.py` |
| `Embedder` gains `version` and a `role` argument (`document` or `query`) | SPEC, `modules/embedder/interface.py` |
| `Store` gains `nodes_without_vectors`, `put_vectors`, `clear_vectors`; both searches take `done_since`; keyword search takes words, not a query string | SPEC, `modules/store/interface.py` |
| Candidate source `parent`, for an ancestor added | `contracts/candidates.schema.json`, `core/types.py` |
| Seed nodes may carry `completed_at` | `contracts/seed_tree.schema.json` |
| `POST /reindex` added | `apps/api/main.py` |

The database schema and the output contract are unchanged.

### Data

| Change | Files |
| --- | --- |
| New invented busy tree: 184 nodes, 8 people, look-alike projects, mangled names, deep subtasks, done and dropped items | `data/seed_trees/busy_tree.json` |
| 81 new cases, 132 in all. Three carry a `review` note | `data/dev/m1_cases.jsonl`, `docs/case_review.md` |
| Shop tree: T8 done 6 Dec 2026, T9 done 20 Oct 2026 | `shop_owner_tree.json` |

## 12 Dec 2026: M2

No question was put to the owner in M2: every choice below took the recommended option, as the
owner asked. The results are in `docs/m2_results.md`.

### Changes to the spec

| Change | Why | Files |
| --- | --- | --- |
| The rules module uses its own date and repeat patterns; dateparser is dropped | Its results depend on its version and settings and could not be reproduced in the Dart port. The patterns give the written hints for all 132 cases | SPEC (modules table, stack table), `modules/rules/` |
| `Placer.propose` takes `now` and `tz` | The model has to see today's date to tell "Monday" from "last Monday" | SPEC, `modules/placer/interface.py` |
| `Validator.check` takes `tz` | "In the past" is judged in the user's time zone | SPEC, `modules/validator/interface.py` |
| The llama.cpp placer has `split(text)`, used when `passes: 2` | The spec's two-pass mode needs a first call that only splits | SPEC, `modules/placer/llamacpp.py`, `core/pipeline.py` |
| In two-pass mode the split request comes after the same fixed prompt as the proposal | A separate short split prompt threw away the cached fixed part, so the proposal paid for 3,200 tokens again: about 100 s more a case here, and the same on a phone. Now the split adds about 5 s | SPEC (model call), `modules/placer/llamacpp.py` |
| The validator sets a task's bucket from its other fields | Decision rules section 10 fixes the bucket from `waiting_on`, `starts_at` and the parent, so it is a rule, not a judgement. All 143 expected items follow it. Only `someday_maybe` and `reference`, which come from wording, are left to the model. It raised the baseline by 2 to 8 cases per model | SPEC (validation rule 8), `modules/validator/default.py` |

### The model's raw format and grammar

The output contract is unchanged. What the model writes is a shorter form that the placer maps
to it (`modules/placer/codec.py`):

| Choice | Why |
| --- | --- |
| Short labels for everything stored: C1… candidates (shuffled per request), INBOX, P1… people, T1… dates, R1… repeats, new_1… new items, person_1… new people | As the spec says; also keeps answers short |
| `"count"` is written before the items, and the grammar then allows exactly that many (at most 10) | Without it, the small models kept listing candidates as new items until the token limit (565 to 1,400 tokens). With it, about 100 |
| The parent a new item may take depends on its type, in the grammar | A task directly under a domain can no longer be written |
| Strings in the grammar have no length limit | A limit (`{1,300}`) made sampling many times slower in llama.cpp |
| Prompt text lives in `modules/placer/prompt_files/`: instructions, split instructions and 6 worked examples as chat turns, before the request | The fixed part comes first so llama.cpp can keep it cached between requests |
| Temperature 0; one retry at 0.4; then the Inbox fallback | A retry was needed in 3 of 396 one-pass calls, all with Qwen3 |
| Thinking is switched off in the chat template | The grammar forbids it, and models that expect to think first did worse when cut off |

### A second raw format: compact (speed step)

Added after the baseline with the owner's agreement. The output contract is unchanged; only what
the model writes changes, and the placer maps it to the same proposal.

| Choice | Why |
| --- | --- |
| `format: compact` in `config.yaml` makes the model write one line per item (`modules/placer/compact.py`, `prompt_files/instructions_compact.txt`); `format: json` stays the default | Answers are a quarter of the length (median 29 tokens against 88 to 112) and the median time halves. SmolLM3 keeps its score (33); Granite drops from 41 to 32. Details in `docs/m2_results.md` |
| No intent word and no item count before the items: the intent follows from the lines, and an `end` line closes the answer | Written first, both were guesses the rest of the answer then had to match: a correct "done" line was lost after "capture", and a high count made the model pad |
| A quote can only be a run of the user's words (the grammar is built from the message) | The model copied the item's title as the quote, so the validator rightly turned updates into questions |
| In an update line no quote follows the label, and a title cannot contain ">" | The request shows each label followed by a quoted path, and the model copied paths as titles |
| `after=`/`before=` became `blocked_by=`/`blocks=`; a reschedule needs a date | Fewer wrong links, and no reschedule with nothing to move to |
| The test helper for grammars is now a small GBNF matcher (`modules/placer/tests/gbnf_match.py`) that also rejects rules that name a missing rule, as llama.cpp does | The regex conversion could not handle the per-word quote rules |

### Models

| Model | Licence (checked 12 Dec 2026) | File | Kept for |
| --- | --- | --- | --- |
| Qwen3-1.7B | Apache-2.0 | Q4_K_M, 1.28 GB | the 1.5B size class |
| SmolLM3-3B | Apache-2.0 | Q4_K_M, 1.92 GB | 3B |
| Granite 4.2 3B | Apache-2.0 | Q4_K_M, 2.24 GB | 3B |

Left out: Llama 3.2 (licence conditions on commercial use), LFM 1.7B (revenue limit), Qwen2.5-3B
(no commercial use), Gemma 4 E2B (smallest file 3.35 GB, over the download limit), Phi-4-mini
(3.8B, over the size range). Details in `modules/placer/known_models.py`.

### Validator behaviour added beyond the spec's list

| Case | Result |
| --- | --- |
| A new person nothing waits on | Dropped quietly |
| A "new" person whose name matches a known one | Becomes the known person |
| A date-only reminder or follow-up | 09:00 is added before the schema check, since the schema needs a time |
| An update whose every change the validator removed | Becomes `capture` if new items remain, otherwise `unclear` with the questions it asked. An update with no items that the model wrote itself stays `update` (phase 2 edits such as c42) |

### Tools

| Tool | What it does |
| --- | --- |
| `make llm LLM=...` | Downloads a pinned model and checks its size |
| `make eval-model LLM=... PASSES=1` | Runs the development cases with a real model into `results/m2/`. It saves each case as it goes and resumes after a restart |
| `python -m eval.revalidate results/m2/*.json` | Scores stored runs again with the current validator, without running the model |
| `make m2-report` | Tables by case type, by check, and speed, for every run |
| `make bench-sizes`, `bench/phone/run_bench.sh`, `make bench-report` | The phone benchmark: token counts from the laptop runs, the script for Termux, and the table from its results |

## 13 Dec 2026: M3

No question was put to the owner; every choice took the recommended option. The phone speed
limits proposed in M2 count as agreed: a typical answer within 15 s, 95% within 30 s, peak
memory under 2.5 GB without the repacked copy of the weights.

### Changes to the spec

| Change | Why | Files |
| --- | --- | --- |
| The mic uses the browser's speech recognition **on the device only** (`processLocally`). Where the browser cannot, the mic is off and the text is typed | Chrome and most browsers send the audio to their maker's servers, which breaks "no real user text goes to any cloud service". On-device recognition exists in Chrome and Edge but is not yet stable everywhere, so on some machines the mic will stay off. Local Whisper (spec, `stt`) is the fallback if that matters; it is a new dependency, so it waits for the owner | SPEC (modules, stack), `apps/web/speech.js` |
| `RulesEngine.next_due(rule, repeat_from, due, today)` | Completing a repeating task moves it to its next date (decision rules 15), and only the rules module may work out a date | SPEC (interfaces), `modules/rules/repeats.py` |
| `Store.save` takes `capture_id` and `next_due` and returns each ref with its stored ID; `get_capture` and `captures` are added; `log_capture` replaces a record with the same ID | The edit log names the capture behind each change; the review needs the logged capture back for each answer round and for the save | SPEC (interfaces), `modules/store/` |
| `Scheduler.pending()` | The test page shows what is coming and raises browser notifications from it | SPEC (interfaces), `modules/scheduler/` |
| Routes `/captures`, `/captures/{id}`, `/scheduled`, and the page at `/` | To see the correction in `capture_log`, which M3's "Done when" asks for | SPEC (API) |
| The capture log row is written when the proposal is made, and `model_output` is the proposal after the validator | It is what the user saw, so the difference to `final_output` is the user's correction. The validator is plain code, so its input can be reproduced | SPEC (correction log) |
| Past corrections are not yet put into the prompt (`examples_used` stays empty) | The log now holds them, with an embedding of each text for finding similar ones. Showing them to the model changes the prompt, which belongs with M4's training data | `modules/store/*` (`similar_captures` says M4) |

### Behaviour added beyond the spec's list

| Case | Result |
| --- | --- |
| Saving | All or nothing: one item breaking a tree rule saves no item and no new person, and the capture stays open for review |
| A repeating task marked done | A row in `completions`; `due` moves to the next date (from the old due date, or from today with `repeat_from: completion`); a reminder keeps its distance from the due date. Marked done by hand through `/nodes`, it is refused: it would stop repeating |
| Notifications | Every time field of a saved open node becomes one; a date with no time is notified at 09:00, the default a reminder gets. Times already past are skipped. An updated node's earlier notifications are cancelled first |
| Review defaults | Stated items start ticked; suggested items, new domains and new people start unticked. A duplicate saves nothing |
| A capture saved once | A second save or another answer round is refused (409) |
| Time zones | The page sends its own time zone and moment. `tzdata` (Apache-2.0, about 500 KB) is now a dependency, so old names such as "Asia/Calcutta", which some browsers report, are understood on every OS |

## 13 Dec 2026: M4 (training data and tooling)

### Decisions by the owner

| Decision | Detail |
| --- | --- |
| No cloud model writes the training data | The coding assistant writes every training case itself. The spec asks to confirm that the generator's terms allow training a model for a paid product; the owner read Anthropic's terms and accepted them for this use on 13 Dec 2026 |
| Training runs on AWS | `g6.xlarge` (L4) or `g5.xlarge` (A10G), 16-bit LoRA, started by the owner; only invented examples and public base models go there (`docs/m4_training.md`) |
| M4 trains in the compact answer format | The fine-tuned model gets a one-line system text and no worked examples (`modules/placer/prompt_files/instructions_tuned.txt`) |

### Changes to the spec

| Change | Why | Files |
| --- | --- | --- |
| Training data is written as short YAML cases (`data/train/src/`) over invented training trees (`data/train/trees/`), expanded and checked by the same case checker as the dev set | One format and one checker for every case; the YAML keeps the writing fast | `training/author.py`, `training/tree_outline.py` |
| `data/sets.json` lists which trees belong to dev, training and golden; a test refuses a tree in two sets or a training input equal to a dev or golden input | Keeps training data out of every score | `training/tests/test_sets.py` |
| A training example's request is built by real retrieval; an item retrieval misses is added to the candidates | The model learns from what it will really see; a miss would otherwise teach a wrong answer. Retrieval found every needed item in 905 of 922 cases; the misses were all streams | `training/build_examples.py` |
| The placer option `tuned:` runs a fine-tuned GGUF with the short prompt; `make eval-tuned` scores it | To compare a fine-tuned model with the M2 baseline on the same dev cases | `modules/placer/llamacpp.py`, `eval/run_eval.py` |

### Rules module: time phrases added

Found while writing the training cases; each is a way the owner speaks (`docs/speech_style.md`).

| Said | Before | Now |
| --- | --- | --- |
| "the 20th", "by 22nd", "12th morning" | no date | the next such day of the month; not when a counted word follows ("the 2nd floor", "the 3rd instalment") |
| "Saturday the 27th" | two dates | one: the 27th |
| "Saturday 5 p.m." (no "at") | Saturday, and 5 p.m. today | Saturday at 17:00 |
| "tonight at 9", "at 8 tonight" | 09:00, 08:00 | 21:00, 20:00 |

Not yet understood, and avoided in the cases: "next week", "by April" (a month alone), "every
evening at 6", "first of every month".

## Still open

- What counts as "fits no existing domain" for a new domain.
- Who checks the golden set and the 5% spot-check samples.
- The spec's later questions: day planning, base model, cloud LLM and budget, which chats to
  export.
- Which phone the benchmark runs on (M2; see `docs/m2_results.md`).
- The AWS region, the GPU quota and the first training run (M4; `docs/m4_training.md`).
- No decision rule covers changing a repeat's day ("from now on make it Wednesday").
