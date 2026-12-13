# Sahai Capture Engine prototype

Exported 12 Dec 2026 from the living doc. If this file and the doc disagree, the doc wins.

Edited in this repo on 12 Dec 2026 to fix contradictions and gaps. Every edit is listed in `docs/CHANGES.md`. Carry them back into the living doc, or the next export will bring the contradictions back.

## Overview

This prototype proves that a fine-tuned small language model (SLM) plus RAG over the user's own GTD tree can turn spoken brain-dumps into correctly placed GTD items, with no user data ever sent to a cloud LLM.

It is a throwaway test bench, not the product. The real Sahai app is Flutter/Dart and runs everything on the phone. The prototype exists so the model, retrieval, prompt and output format can be tuned fast on a laptop. The pieces that matter then carry over unchanged to Flutter: the model file, the embedding model, the JSON contract, the database schema and the test set.

Example input it must handle: *"I have 5 credit cards and 3 bank accounts, I'm opening one more. One card for business, one for petrol, one my father manages for the family, some for splits. First task: list the benefits of each card."* Expected result: one new project under Personal, with a goal, notes holding the use cases, one stated next action, and suggested tasks the user must approve.

## Scope

The prototype covers the full capture loop on a laptop or a self-hosted server: text or voice in, a proposed GTD tree out, user review, then save.

**In scope**

- Hierarchy: Domain > Project or Stream > Task > Subtask, plus an Inbox
- Placement: new or existing parent at every level, duplicates, suggested tasks, clarification questions
- Clarification answers that revise a proposal
- Intent detection: capture, update, query, feedback or unclear. Capture and update are acted on
- Updates to existing items: marking done, rescheduling, handing a task to someone, and noting progress on a task that is partly done
- Time and people: reminders, deadlines, appointments, waiting on a person with a follow-up date, task dependencies, repeating stream tasks, contexts
- Hybrid RAG: vector + keyword search over the GTD tree, path-aware, active items first
- An SLM running locally through llama.cpp, with JSON output forced by a grammar
- A rules pre-pass for dates, contexts and exact name matches
- A validation layer and a review screen with accept, edit and reject
- Correction logging, stored locally only, with past corrections reused as prompt examples
- Written decision rules that define the correct output for every case type
- A synthetic training data generator, a LoRA fine-tune and a GGUF export
- An evaluation harness with a development set for everyday choices and a golden release-gate set that gains real samples over time
- Benchmarks on a real Android phone: untuned models first, the fine-tuned model last

**Out of scope**

- The Flutter app itself, sync, accounts and multi-user support
- The other voice edits to the existing tree (move, convert, rename, merge, drop) during phase 1. They are planned as phase 2, after capture passes M5
- Answering questions by voice ("what's due Monday?"). The model recognizes them; the prototype only reports the intent
- Spoken replies (text-to-speech)
- Cloud LLM calls on real user data (cloud use is limited to generating synthetic training data)
- A production-grade UI, auth or deployment hardening

## Architecture

One capture request runs seven steps, all locally. The last step also hands approved reminders and follow-up dates to the scheduler module. The model only proposes a tree; validation code and the user decide what gets saved.

```
1. stt         speech to text. Swappable and outside the core: the core only takes text.
               Browser recognizer in the prototype, Android built-in STT in the app.
2. rules       plain code: dates in the user's time zone, repeat rules, contexts,
               exact and alias name matches.
3. retrieval   hybrid search (vector + keyword) over the tree.   READS the store.
4. placer      the SLM: split and place. Returns intent + a tree of items.
               Only the labels of retrieved candidates are allowed.
5. validator   plain code: IDs resolve, type rules hold, stated items match the input.
6. review      the user accepts, edits or rejects each item. Nothing is saved without approval.
7. save        store + scheduler: saves nodes, re-embeds paths, sets reminders,
               logs the correction.                              WRITES the store.

store = one SQLite file: nodes, people, contexts, node_vec, node_fts, capture_log, edit_log, completions
```

Retrieval reads from the same SQLite file the save step writes to, so every saved item improves the context for the next capture.

## Modules

The engine is split into small modules, each behind one interface, so any implementation can be swapped without touching the others. Speech-to-text stays outside the core: the core only takes text. The Flutter app can feed it Android's built-in recognizer and reuse everything else unchanged.

| Module | Takes → gives | Prototype implementation | Flutter implementation |
| --- | --- | --- | --- |
| `stt` | audio → text | Browser speech recognition in the test page, on the device only (`processLocally`; no cloud recognition, M3); optional local Whisper for accent tests | Android built-in `SpeechRecognizer` via a Flutter plugin |
| `rules` | text, known names (each with its ID and aliases), time zone → hints (resolved dates, repeat rules, contexts, name matches) | Python: own patterns, no date library, so the Dart port can match it exactly | Dart port |
| `embedder` | texts → vectors | Small multilingual embedding model | Same model via ONNX Runtime |
| `store` | nodes, people, searches, capture logs | SQLite + sqlite-vec + FTS5 | Same schema in Flutter SQLite |
| `retrieval` | text, hints → candidates (nodes and people) | Hybrid merge, active-only filter, top-k per level (uses `embedder` + `store`) | Dart port |
| `placer` | text, hints, candidates, past corrections → proposal | GGUF model via llama.cpp + grammar; a mock for tests | Same GGUF via a llama.cpp Flutter binding |
| `validator` | proposal → checked proposal | Plain Python | Dart port |
| `scheduler` | saved items with times → reminders | Writes to a log and shows a browser notification | Android local notifications via a Flutter plugin |
| `pipeline` | text → proposal; final → saved IDs | Wires the modules together, nothing else | Dart port |
| `api` + `web` | HTTP and the test page | FastAPI + one static page | Replaced by the Flutter app |

**Model call.** The model gets one compact prompt: the rules pre-pass hints (each resolved date under a short label T1, T2, … and each repeat rule under R1, R2, …), the retrieved candidates (each with a short label and its full path, in shuffled order), up to three similar past corrections, and the user's text. The untuned baseline also gets the GTD rules in its prompt; the fine-tuned model has learned them and runs without. It returns the JSON defined in the output contract section. The grammar is built per request: it forces valid JSON, fixes the field order and allows only the labels of the retrieved candidates and of the resolved dates and repeat rules. The grammar makes the output well-formed, not correct. M2 compares one pass (split and place together) with two passes (extract items, retrieve per item, then place). In two-pass mode the split request comes after the same fixed prompt (instructions and examples) as the proposal, so the cached state of that part serves both calls. (M2)

**Retrieval.** Embed the whole input and overlapping windows of about 30 words, because speech transcripts often have no sentence breaks. Search vector and keyword indexes, merge the results, keep only open items plus those completed in the last 14 days, and return the top matches at each level: about 3 domains, 5 projects or streams and 8 tasks (tasks and subtasks). The two rankings are merged by reciprocal rank fusion. Every ancestor of a node kept is offered too, so a new item can go next to a match, and so can every node the rules module named exactly. What is embedded for a node is its path, plus its aliases. Vectors are rebuilt lazily: a rename or move clears the vectors of the node and everything under it, and the next retrieval embeds whatever has no vector for the current model version. Names the speech recognizer gets wrong are matched through aliases stored on nodes and people ("hike" finds HYQE). The Inbox is always offered as a candidate parent.

**Name matches in the rules pre-pass.** The rules module matches a whole title, a whole person name or a whole alias, ignoring case. It never matches part of a title: "new bank account" does not match the task "Open new bank account". Partial and fuzzy matches are the retrieval module's job.

**Validation.** Plain code checks the model output before the user sees it. Rules are listed in the output contract section.

**Correction log.** Each capture stores the raw text, retrieved candidates, model output and the user's final version. It stays local and becomes evaluation and training data. The row is written when the proposal is made and updated after each answer and on save; `model_output` is the proposal as the user was shown it, after the validator. (M3)

### Interfaces

Shared types (`Node`, `Person`, `KnownName`, `Hints`, `Hit`, `Candidates`, `Item`, `Proposal`, `CheckedProposal`, `CaptureRecord`) are defined once as JSON Schema in `contracts/`. Python dataclasses and Dart classes are both checked against it, so the two sides can't drift. `Context` and the two file formats (`seed_tree`, `dev_case`) have schemas there too.

```python
class SpeechToText(Protocol):     # modules/stt — outside the core
    def transcribe(self, audio: bytes, lang: str) -> str: ...

class RulesEngine(Protocol):      # modules/rules
    def hints(self, text: str, known_names: list[KnownName], contexts: list[Context],
              now: datetime, tz: str) -> Hints: ...
    def next_due(self, rule: str, repeat_from: str | None, due: str | None, today: date) -> str: ...
    # The next due date of a repeating task that was just done (M3).
    # KnownName: id, kind (node | person), name, aliases. Name matches carry IDs, so plain strings are not enough.

class Embedder(Protocol):         # modules/embedder
    version: str                   # model name and revision, stored beside each vector
    def embed(self, texts: list[str], role: str = "document") -> list[list[float]]: ...
    # role: "document" for stored paths, "query" for what the user said. Some models prefix them differently.

class Store(Protocol):            # modules/store
    def tz(self) -> str: ...
    def load_seed(self, seed: dict) -> None: ...
    def tree(self) -> list[Node]: ...
    def get_node(self, node_id: str) -> Node: ...
    def add_node(self, fields: dict, source: str = "manual") -> Node: ...       # manual edits, M0
    def update_node(self, node_id: str, changes: dict, source: str = "manual") -> Node: ...
    def drop_node(self, node_id: str, source: str = "manual") -> Node: ...
    def delete_node(self, node_id: str, source: str = "manual") -> None: ...
    def people(self) -> list[Person]: ...
    def contexts(self) -> list[Context]: ...
    def edits(self) -> list[dict]: ...                                        # the edit log
    def nodes_without_vectors(self, version: str) -> list[Node]: ...          # new, renamed, moved, or another model
    def put_vectors(self, vectors: dict[str, list[float]], version: str) -> None: ...
    def clear_vectors(self) -> None: ...                                      # for /reindex
    def search_vector(self, vec: list[float], k: int, types: list[str], done_since: str) -> list[Hit]: ...
    def search_keyword(self, words: list[str], k: int, types: list[str], done_since: str) -> list[Hit]: ...
    # Search returns open nodes and nodes done at or after done_since; never dropped ones or the Inbox.
    def find_people(self, name: str) -> list[Person]: ...
    def similar_captures(self, vec: list[float], k: int) -> list[CaptureRecord]: ...
    def save(self, items: list[Item], new_people: list[NewPerson] = (),
             capture_id: str | None = None,
             next_due: dict[str, str] | None = None) -> dict[str, str]: ...
    # All or nothing. Returns each ref (items and new people) with its stored ID. next_due:
    # the next due date of each repeating task being completed, from the rules module (M3).
    def log_capture(self, record: CaptureRecord) -> None: ...                 # insert or replace
    def get_capture(self, capture_id: str) -> CaptureRecord: ...
    def captures(self, limit: int = 20) -> list[CaptureRecord]: ...           # newest first

class Retriever(Protocol):        # modules/retrieval
    def candidates(self, text: str, hints: Hints, now: datetime) -> Candidates: ...
    # now decides which done items are still recent.

class Placer(Protocol):           # modules/placer
    def propose(self, text: str, hints: Hints, candidates: Candidates,
                now: datetime, tz: str,                      # shown to the model
                examples: list[CaptureRecord] = (),          # similar past corrections
                previous: Proposal | None = None,            # set when answering a clarification
                answers: dict[str, str] | None = None) -> Proposal: ...
    # The llama.cpp placer also has split(text) -> list[str], used when config sets passes: 2.

class Validator(Protocol):        # modules/validator
    def check(self, proposal: Proposal, text: str, hints: Hints, candidates: Candidates,
              now: datetime, tz: str) -> CheckedProposal: ... # the corrected proposal plus a list of flags
    # hints, candidates, now and tz are needed for the checks on dates, IDs and type rules.
    # tz: dates are local, so "in the past" is judged in the user's time zone.

class Scheduler(Protocol):        # modules/scheduler — outside the core, like stt
    def schedule(self, node_id: str, at: datetime, kind: str) -> None: ...  # kind: remind | follow_up | due | start
    def cancel(self, node_id: str) -> None: ...
    def pending(self) -> list[tuple[str, datetime, str]]: ...                # what is still to come
```

### Rules for module code

- The core pipeline takes text, never audio.
- Modules talk only through these interfaces and the shared types. No module imports another module's internals.
- `core/pipeline.py` is the only file that wires modules together. `config.yaml` picks each implementation (for example `placer: llamacpp` or `placer: mock`).
- Rules that more than one module needs live in `core/` as plain functions: the tree's structure rules in `core/tree_rules.py`, text comparison in `core/text.py`.
- Each module folder holds `interface.py`, one or more implementations, its own tests and a short README.
- Every module has a fake or mock implementation, so each one can be tested alone.
- Keep files small and named after what they do. Prefer plain functions and dataclasses over clever abstractions.

## Data model and output contract

Every placement is the same decision: pick a parent and a type. The schema and the JSON contract are built around that.

**Projects and streams.** Both sit directly under a domain and hold tasks.

|  | Project | Stream |
| --- | --- | --- |
| What it is | Work with a finish line | Ongoing work that never finishes |
| Deadline or target | Yes | No |
| Can be marked done | Yes, when the outcome is reached | No. Only its tasks get done |
| Tasks can repeat | No | Yes |
| Example | "One card or account per purpose" | "Bills and payments", holding "Pay credit card bill" |

A task that belongs to no project goes under the best-matching stream. Tasks inside a stream can still have their own due dates and reminders, and they can repeat daily, weekly, monthly or at any other interval. The model picks project or stream by one test: is there a finish line?

**Tables (SQLite)**

| Table | Columns |
| --- | --- |
| `nodes` | id, type (domain / project / stream / task / subtask / inbox), parent\_id, title, aliases, outcome, notes, gtd\_bucket, context, status (open / done / dropped), path (denormalized "Domain > Project > Task"), created\_at, updated\_at, completed\_at |
| `nodes` (time and dependency columns) | due, remind\_at, starts\_at, follow\_up\_at, defer\_until, waiting\_on (person id), blocked\_by (node id), repeat (recurrence rule in iCalendar RRULE form), repeat\_from (due date or completion date) |
| `completions` | id, node\_id, completed\_at. One row each time a repeating task is done |
| `contexts` | name, aliases (trigger words). The user's own list of GTD contexts |
| `edit_log` | id, capture\_id, node\_id, action, source (manual / capture), before, after, created\_at, undone\_at. One row per change to an existing node, with its state before and after |
| `meta` | key, value. Schema version, default time zone, ID counters |
| `people` | id, name, aliases, domain\_id |
| `node_vec` | node\_id, embedding (sqlite-vec, 384 floats), embedding\_model\_version |
| `node_fts` | FTS5 index over title, aliases, path, notes |
| `capture_log` | id, raw\_text, now, tz, rules\_hints, candidates, examples\_used, model\_output, answers, final\_output, embedding, model\_version, created\_at |

Renaming or moving a node re-embeds it and all its descendants, because their paths change.

Notes on the tables:

- **Inbox.** The Inbox is one fixed row with type `inbox` and no parent. It is never created, moved, completed, dropped or deleted. `inbox` is a type only for that row: an item in a proposal never has it.
- **Path.** A node's path is the titles from the top of the tree down to the node itself, joined by " > ": `Personal > Money admin > Open new bank account`. A domain's path is its own title. An Inbox item's path starts with the Inbox: `Inbox > Decide what to do for work`.
- **IDs.** In the prototype a new node gets a type prefix and a counter: D (domain), P (project), S (stream), T (task), ST (subtask), PE (person). The Inbox is `IN`. Code never reads meaning from an ID. The final scheme follows Sahai's Flutter data model (open question).
- **`gtd_bucket`.** A domain, a stream and the Inbox row have none. A project's is `project`. Tasks and subtasks get theirs from the decision rules.
- **`blocked_by`.** One blocker per node. A second blocker is never written over the first (see the validation rules).
- **`repeat_from`.** `due` (the default) or `completion`. It is set from the proposal's `repeat_from` field.
- **`capture_log`.** `now` and `tz` are the request's time and time zone, so date resolution can be replayed in evaluation and training. `answers` holds the clarification answers, and `examples_used` the IDs of the past corrections shown to the model.
- **Contexts.** Each user has a list of contexts, starting with calls, computer, errands, home and office. Each has trigger words ("call", "phone" and "ring" for calls). A node's `context` is one context's name.
- **Edit log.** Every change to an existing node is logged with the node before and after, whether it came from a manual edit or a capture, so it can be undone.
- **Dropped and done parents.** Dropping or completing a node changes that node's status only. Its descendants keep their own status and count as inactive while an ancestor is dropped or done. **(proposed)**

**Model output**

```json
{
  "intent": "capture",
  "items": [
    {"ref": "new_1", "action": "create", "type": "project",
     "source_span": "I have 5 credit cards and 3 bank accounts",
     "parent_id": "D1", "title": "One card or account per purpose",
     "outcome": "Always know what I spent and who owes whom",
     "notes": "5 cards, 3 accounts, +1 new. Uses: business, petrol, family (father manages), splits",
     "gtd_bucket": "project", "is_suggested": false},
    {"ref": "new_2", "action": "create", "type": "task",
     "source_span": "list the benefits of each card",
     "parent_ref": "new_1", "title": "List benefits of each card",
     "gtd_bucket": "next_action", "is_suggested": false},
    {"ref": "new_3", "action": "link_existing", "type": "task",
     "existing_id": "T88", "parent_ref": "new_1",
     "title": "Open new bank account", "is_suggested": true}
  ],
  "clarifications": [
    {"ref": "new_3", "question": "Is the new account personal or for the business?"}
  ]
}
```

Field rules:

- `intent`: `capture`, `update`, `query`, `feedback` or `unclear`. `capture` has only new items. `update` changes existing items, alone or together with new ones. The prototype acts on these two. For the others it returns the intent with no items, and the test page says the request isn't supported yet. `feedback` is a correction to the assistant's last answer ("make it one line")
- `action`: `create`, `link_existing` (move an existing node under the parent named in the item) or `duplicate_of` (already exists, create nothing). `link_existing` changes nothing but the node's parent. Four more actions change an existing item named by `target_id`: `complete`, `reschedule`, `hand_over` and `add_note` (see "Updates to existing items" below). Phase 2 operations such as `move` and `rename` are added here too, so the contract keeps its shape when the assistant grows
- Field order is fixed by the grammar: `ref`, `action`, `type`, `source_span`, then the parent, then everything else. The model states its evidence before it picks a place
- Parent: `parent_id` for an existing node, `parent_ref` for a node created in the same response, `null` only for a new domain
- IDs: the examples show stored IDs from the demo tree (D1, T88). In the prompt and in the model's raw output, candidates carry short per-request labels (C1, C2, …) in shuffled order, and the pipeline maps them back
- Dates and repeat rules work the same way. The stored proposal holds the resolved values, as in the examples. In the prompt and the raw output each resolved date has a label (T1, T2, …) and each repeat rule has one (R1, R2, …); the model writes only the label and the pipeline writes the value. When a repeat is attached, the pipeline also sets `due` to its next occurrence. **(proposed; confirmed with the grammar in M2)**
- `source_span`: the user's own words the item came from. Required for every item that isn't suggested, and for every `duplicate_of`
- `is_suggested: true` means the user didn't ask for it. It is shown unchecked and never saved without approval. On a `link_existing` item it describes the move: when the user mentioned the existing item but did not ask to move it, the item is suggested and `source_span` quotes the mention
- `new_people`: people the user named who are not in the people list, each with a `ref` (person_1, person_2, …) and a `name`. An item points at one with `waiting_on_ref`
- `repeat_from`: `due` or `completion`, on an item that has a `repeat`. Left out means `due`
- Optional: `context` and the time fields described below
- Clarification answers go back to the model with the previous proposal, and it returns a revised proposal in the same format

**Time, people and dependencies**

A spoken time can mean three different things, and each gets its own field. The rules module resolves every time phrase to an exact date first; the model only decides which field it belongs to and which item it attaches to. The model never writes a date itself.

| The user says | Meaning | Fields set |
| --- | --- | --- |
| "Remind me at 5pm" | A notification at that time | `remind_at` |
| "This should be done before Friday" | A hard deadline | `due` |
| "Check the update from Mr X next Monday" | Waiting on a person, with a follow-up date | `gtd_bucket: waiting_for`, `waiting_on`, `follow_up_at` |
| "Tomorrow at 2 p.m. the AC serviceman will come" | An appointment: the item itself happens then | `starts_at`, `gtd_bucket: calendar` |
| "Call the bank Monday at 11" | An action planned for a day or time, with no other wording | `starts_at`, `gtd_bucket: calendar` |
| "Not before January" | Hidden until then | `defer_until` |
| "After the account is open, apply for the card" | One task waits for another | `blocked_by` |
| "Pay the credit card bill every month on the 5th" | A stream task that repeats | `repeat`, with `due` set to the next occurrence |

```json
{"ref": "new_4", "action": "create", "type": "task",
 "source_span": "check the update from Mr X next Monday",
 "parent_id": "P2", "title": "Get update from Mr X",
 "gtd_bucket": "waiting_for", "is_suggested": false,
 "waiting_on": "PE7",
 "follow_up_at": "2026-12-14T09:00",
 "blocks": "T88"}
```

- In the output, `blocks` names an existing task that this item holds up. The store saves it as `blocked_by` on that task. If that task already has a different blocker, the link is flagged and not applied.
- When the task that must finish first is also created in the same proposal, the waiting item uses `blocked_by_ref` instead of `blocked_by`.
- A person not found in `people` is proposed as a new person in `new_people` and needs a tap on the review screen. The item points at them with `waiting_on_ref` instead of `waiting_on`.
- A reminder or follow-up with no time ("remind me on Monday") uses a default of 09:00, shown on the review screen. The rules module resolves only what was said, so its hint is the date alone. The validator adds 09:00 once the model has put that date in `remind_at` or `follow_up_at`. In `due` and `defer_until` the date stays a date.
- "Next Monday" always means the first Monday after today. The review screen shows the exact date.
- "This" with nothing clear to point at becomes a clarification question, not a guess.
- Repeating tasks live in streams. The rules module turns "every day", "every Monday", "every month on the 5th" or "every 3 months" into a repeat rule, and the model only attaches it to the right task. The model never writes a repeat rule itself.
- A repeat with no day or time ("every month") starts from the day it was said. The review screen shows the next three dates.
- Completing a repeating task does not close it. The completion is logged, and `due` and `remind_at` move to the next occurrence. `repeat_from` decides whether the next date is counted from the due date or from the day it was actually done.
- A context is attached the same way as a date. The rules module finds the trigger word ("call") and offers the context; the model attaches it to the right item or leaves it off.
- After the user approves, `pipeline` hands every `remind_at`, `follow_up_at`, `due` and `starts_at` to the `scheduler` module. For a repeating task, the scheduler is re-armed after each completion.

**Updates to existing items**

Most of the owner's real messages change something that already exists, so four update actions are part of phase 1. Each names its target with `target_id` and always quotes the user (`source_span`); an update is never a suggestion.

| The user says | Action | What changes on the target |
| --- | --- | --- |
| "Bank done" | `complete` | Status becomes done. Allowed on projects, tasks and subtasks, never on a stream. A repeating task moves to its next date instead |
| "Move the laptop drop to Monday" | `reschedule` | One time field gets a new value: the one the user names ("move the follow-up"), else the one the item already has |
| "Now it is Faiz's work, I'll follow up tomorrow" | `hand_over` | The item becomes `waiting_for`, with `waiting_on` (or `waiting_on_ref` for a new person) and, if a date was given, `follow_up_at` |
| "I think 80% is done" | `add_note` | The item stays open. The user's words are added to its notes |

```json
{
  "intent": "update",
  "items": [
    {"ref": "new_1", "action": "complete",
     "source_span": "new bank account is done", "target_id": "T88"},
    {"ref": "new_2", "action": "reschedule",
     "source_span": "move the exporter install to Monday", "target_id": "T51",
     "due": "2026-12-14"},
    {"ref": "new_3", "action": "create", "type": "task",
     "source_span": "order the cheque book", "parent_id": "S1",
     "title": "Order the cheque book", "gtd_bucket": "next_action", "is_suggested": false}
  ]
}
```

- One input can update and add together. Its intent is `update`.
- The target is found by retrieval, the same way a parent is. With no clear target the model asks; it never guesses.
- When the user says only a time ("move it to 2 p.m."), the rules module marks the hint `time_only`, and the item keeps its own day.
- Nothing changes until the user approves. Every applied update is written to `edit_log` with the item's state before and after, so it can be undone.
- The other edits (move, convert, rename, merge, drop) stay in phase 2. In phase 1 a request for one of them returns intent `update` with no items.

**Validation rules (code, not model)**

1. Output matches the schema. The grammar already makes this near-certain.
2. Every `parent_id`, `existing_id`, `target_id`, `waiting_on`, `blocked_by` and `blocks` resolves to a stored node or person. Every `parent_ref`, `blocked_by_ref` and `waiting_on_ref` resolves inside the same proposal.
3. Type rules hold: subtask under task; task under project, stream or Inbox; project and stream under domain; domain at the top. A stream never has a due date or an outcome, and it can't be marked done. A `link_existing` item must leave the moved node under a parent its type allows. `complete` is refused on a stream, a domain and the Inbox.
4. A new domain or a new person always needs user confirmation. A new person's name must appear in the input text.
5. Every stated item's `source_span` appears in the input text. The comparison ignores case, punctuation and repeated spaces. An item whose words aren't there is marked as suggested.
6. Every date in the output matches a date the rules module resolved. A date-only value in `remind_at` or `follow_up_at` gets the 09:00 default here. A `time_only` date in a `reschedule` is combined with the target's own day. Every context matches one the rules module offered. A date the model invented is removed and flagged.
7. No time is in the past, counted from the request's `now`. `remind_at` is not after `due`; a `due` with no time counts as the end of that day. `blocked_by` links form no loop, and a `blocks` link to a node that already has a different blocker is flagged and not applied. A repeat rule is allowed only on a task or subtask inside a stream, and it must match one the rules module resolved.
8. Rules hints win for dates and contexts. The model wins for placement. A task's `gtd_bucket` follows from its other fields (decision rules, section 10), so the validator sets it; only `someday_maybe` and `reference`, which come from wording, are the model's choice. (M2)
9. On failure, retry once. If it still fails, drop the item into the Inbox with the raw text.

The validator returns a `CheckedProposal`: the corrected proposal plus a list of flags, each with the item's `ref` (left out when it concerns the whole input), a `code` and a short `message`. The review screen uses the flags to show what was changed and what needs confirmation. The model's own output never contains flags. Starting list of codes, fixed in M0: `needs_confirmation`, `marked_suggested`, `date_removed`, `repeat_removed`, `link_not_applied`, `sent_to_inbox`.

## Tech stack and repo structure

The stack is chosen so the parts that will run on the phone are the same here: GGUF through llama.cpp, the same embedding model, and SQLite with vector and full-text search. Check versions and model licenses at build time, because Sahai will be sold.

| Area | Choice |
| --- | --- |
| Language | Python 3.12, with the environment managed by uv (its Python build can load SQLite extensions on every OS) |
| API | FastAPI + Uvicorn |
| Model runtime | llama-cpp-python (GGUF, grammar-forced JSON) |
| Base model candidates | Small open instruct models, 1.5B–3B (e.g. Qwen, Llama 3.x small, Gemma); pick after the baseline test |
| Embeddings | multilingual-e5-small (MIT), 384 dims, run with ONNX Runtime on the laptop as on the phone. Chosen in M1 over paraphrase-multilingual-MiniLM-L12-v2 and granite-embedding-97m-multilingual-r2 (both Apache-2.0): all three found every needed item in the development cases, and e5-small missed the fewest under stress |
| Storage | SQLite + sqlite-vec + FTS5 |
| Date parsing | Own patterns (`modules/rules/dates.py`, `repeats.py`), in the user's time zone. dateparser was planned; it was dropped in M2 because its results could not be reproduced in Dart |
| Fine-tuning | LoRA via PEFT or Unsloth, export to GGUF, quantize to Q4 |
| Frontend | Static HTML + JS page (`apps/web`), browser speech recognition on the device only: most browsers send audio to their maker's servers, which the no-cloud rule forbids (M3) |
| Packaging | Docker Compose |

```
sahai-capture-engine/
├─ docs/
│  ├─ decision_rules.md # what counts as a correct output; every label follows it
│  └─ speech_style.md   # how the owner speaks and what the recognizer gets wrong
├─ contracts/          # JSON Schemas shared with Dart: node, person, hints, candidates, proposal
├─ core/
│  ├─ types.py          # dataclasses matching contracts/
│  ├─ contracts.py      # loads the schemas and checks data against them
│  ├─ tree_rules.py     # what may sit under what; shared by the store and the validator
│  ├─ text.py           # how a quote is compared with the input
│  ├─ pipeline.py       # the only place modules are wired together
│  └─ config.py         # picks implementations from config.yaml
├─ modules/
│  ├─ stt/              # interface.py, whisper_local.py (optional); browser STT lives in apps/web
│  ├─ rules/            # interface.py, default.py, tests/
│  ├─ embedder/         # interface.py, onnx.py, known_models.py, download.py, fake.py, tests/
│  ├─ store/            # interface.py, sqlite_store.py, schema.sql, tests/
│  ├─ retrieval/        # interface.py, hybrid.py, words.py, fake.py, tests/
│  ├─ placer/           # interface.py, llamacpp.py, mock.py, prompts/, grammar builder, tests/
│  ├─ validator/        # interface.py, default.py, tests/
│  └─ scheduler/        # interface.py, log_scheduler.py, tests/
├─ apps/
│  ├─ api/              # FastAPI routes (prototype only)
│  └─ web/              # static capture + review page, browser STT (prototype only)
├─ data/
│  ├─ seed_trees/       # fake GTD trees for testing
│  ├─ real_samples/     # dictated messages from existing chats and the correction log (git-ignored)
│  ├─ train/            # filtered training examples
│  ├─ dev/              # development set, run after every change
│  └─ golden/           # hand-checked release-gate cases
├─ training/
│  ├─ generate_synthetic.py  # builds the correct output first, then the speech for it
│  ├─ add_speech_noise.py    # applies the speech style guide: no punctuation, fillers, misheard names
│  ├─ build_examples.py      # real retrieval, shuffled candidates, short labels
│  ├─ filter_examples.py     # validator + second-model check + spot-check sample
│  ├─ finetune_lora.py       # output-only loss, early stopping on the dev set
│  ├─ learning_curve.py      # trains on 25%, 50%, 100% of the data
│  └─ export_gguf.sh
├─ eval/
│  ├─ run_eval.py       # scores the quantized GGUF on the dev or golden set
│  └─ failure_report.py # groups failures by case type and cause
├─ models/             # downloaded model files (git-ignored)
├─ config.yaml
└─ docker-compose.yml
```

**API**

| Method | Path | Does |
| --- | --- | --- |
| POST | `/capture` | Text in → proposal (intent, items, clarifications, candidates used) |
| POST | `/capture/{id}/answer` | Answers to clarification questions → revised proposal |
| POST | `/capture/{id}/commit` | User's final version → save, re-embed, schedule reminders, log |
| GET | `/captures`, `/captures/{id}` | The capture log, newest first, with what the user changed in each (M3) |
| GET | `/scheduled` | Notifications still to come; the test page turns due ones into browser notifications (M3) |
| GET | `/` | The test page (`apps/web`) |
| GET | `/tree` | The full GTD tree: every node with its path, plus the people and the contexts |
| POST/PATCH/DELETE | `/nodes` | Manual edits to the tree. DELETE sets the node's status to `dropped`. With `?hard=true&confirm=true` it removes the row instead, only for a node with no children, and clears any `blocked_by` that pointed at it. The Inbox can't be deleted |
| POST | `/reindex` | Rebuild all embeddings, e.g. after a model change |

## Training data and fine-tuning

The model can only be as consistent as its labels and as realistic as its inputs, so training starts from written decision rules and real transcripts, not from the generator.

**Three data sets.** Each has one job, and no user tree or recording session appears in more than one.

| Set | Made from | Used for | How often it is run |
| --- | --- | --- | --- |
| Training | Filtered synthetic examples written by a cloud LLM in the owner's speaking style, plus real samples as they become available | Fine-tuning | Every training run |
| Development | Synthetic and real examples from other users and days | Everyday choices: prompt, settings, when to stop training, which base model | After every change |
| Golden | 500 or more hand-checked cases. Real samples replace synthetic ones as they come in | The release gate only | Once per release candidate |

If the golden set were used for everyday choices, the model would slowly be tuned to it and its score would stop meaning anything.

**Building the data**

1. **Decision rules come first.** `docs/decision_rules.md` defines the correct output for every case type, with tie-breakers: project, stream or task, when to add a suggested task, when to ask, which date field a time belongs to. Every training label, development case and golden case follows it. When a rule changes, the affected examples are regenerated.
2. **The answer is written before the sentence.** The generator builds a synthetic tree, picks a case type and constructs the correct output under the decision rules. Only then does the cloud LLM write speech that expresses that output. The label is correct by construction, not a second guess at what messy text meant.
3. **Inputs follow a speech style guide.** No voice notes are recorded for this project. `docs/speech_style.md` is written from the owner's real dictated messages and lists how he speaks and which words the recognizer gets wrong. Every synthetic input follows it: little punctuation, fillers, self-corrections, updates buried in explanation, misheard names ("HYQE" heard as "hike" or "Haiku") and mixed languages if those are in scope.
4. **Real samples come from use, not from recording sessions.** Two sources: the owner's existing dictated planning chats, exported as they are, and the prototype's `capture_log` once it is in daily use. They are hand-labelled under the decision rules, split by day across the three sets, and names and phone numbers are replaced. Real examples are repeated in training so they are not drowned out by synthetic ones.
5. **Candidates come from the real retrieval module.** Each input runs through `retrieval` against its tree, so the model trains on what it will see in use. The mix includes the right parent present, the right parent missing (correct answer: create new or ask), near-duplicate distractors, empty trees and large trees with hundreds of nodes.
6. **Candidates are shuffled and relabelled.** Retrieval usually ranks the right parent first, so a model could learn to pick the first one. Candidates are shown in random order under short per-request labels (C1, C2, …), which the pipeline maps back to real IDs.
7. **Every example passes three filters.** The validator code must accept it. A second model checks it against the decision rules. A person spot-checks 5% of each batch, and a batch with more than 2% wrong labels in that sample is regenerated.
8. **Every case type is covered in balance.** That includes questions and edit requests (intent only), clarification rounds (previous proposal + answer → revised proposal) and prompts that carry past corrections as examples. Examples where the right answer is to ask are capped, so the model does not learn to ask too often.
9. **The data is varied.** Many synthetic users, tree sizes, naming styles and speaking styles. Near-identical examples are removed.

Before any data is generated, confirm that the cloud LLM's terms allow its output to train a model that ships in a paid product.

**Training the model**

1. **The base model is picked by a pilot.** Each model that passes the phone benchmark in M2 gets a small fine-tune on about 1,500 examples. The best one on the development set gets the full run. Scores before fine-tuning do not predict scores after it well enough to choose on.
2. **The fine-tuned model is trained without the GTD rules in its prompt.** It learns the rules from the examples. The shorter prompt runs faster on a phone. Only the untuned baseline in M2 needs the rules spelled out.
3. **The output has a fixed field order.** The grammar puts `source_span` and `type` before the parent, so the model commits to the evidence before it decides where the item goes.
4. **Only the output is trained on.** The prompt is masked during training, so the model learns to answer, not to repeat prompts.
5. **Training and shipping use the same format.** The chat template in training matches the one llama.cpp applies. All scoring runs on the quantized GGUF with the grammar on, because that file is what ships.
6. **Training stops on the development set.** The checkpoint with the best development score is kept, not the last one.

**Improving it round by round**

1. Score the new model on the development set.
2. Group the failures by case type and by cause: retrieval miss, wrong parent, wrong date field, invented item, asked when it should not have, did not ask when it should have.
3. Generate more examples aimed at the largest groups, filter them, and retrain.
4. When the development score stops improving, run the golden set once. The model replaces the previous one only if it scores higher overall and no lower on any case type.

**Personalization without retraining.** At capture time, the two or three most similar past corrections from `capture_log` go into the prompt as examples. The model adapts to each user's habits while the model file stays the same for everyone.

**How much data.** Start with about 5,000 filtered examples. Train on a quarter, half and all of them and compare development scores. If the score is still rising between half and all, generate more; if it has flattened, more data of the same kind will not help and the failure groups above show what kind is missing. These numbers are starting points to test, not targets.

## Milestones

Six milestones run in order. Each one ends with a check that has to pass before the next one starts. No dates are set yet.

1. **M0: Foundation.** Repo, SQLite schema, seed GTD trees (fake users plus a copy of your own structure), manual tree editing through the API. Decision rules reviewed and agreed. Speech style guide written from the owner's real dictated messages.
   - Done when: a seed tree loads, `/tree` returns it with correct paths, and the decision rules cover every case type in the evaluation table.
2. **M1: Retrieval.** Embeddings, FTS5, aliases, word windows, merge, multi-level top-k, re-embed on rename or move.
   - Done when: for each development case, the correct parent is in the retrieved candidates (target: 95% or more of cases). A case passes when every stored ID its expected answer uses is offered: parents, update targets, duplicates, linked items, blockers and people (owner, 12 Dec 2026). Measured with `make eval-retrieval`.
3. **M2: Baseline model and phone benchmark.** Off-the-shelf 1.5B and 3B instruct models with the prompt and the per-request grammar, no fine-tuning. Rules pre-pass and validation layer. One pass compared with two passes. Every candidate runs on a real mid-range Android phone with a full-length prompt: load time, latency, peak RAM.
   - Done when: the eval harness records a baseline development score for each case type, models too slow for the phone are dropped, and the pass count is chosen.
4. **M3: Review loop.** The frontend page, `/capture`, `/answer` and `/commit`, correction logging, the log scheduler.
   - Done when: you can speak a brain-dump, answer a clarification, fix the proposal, save it, and see the correction in `capture_log`.
5. **M4: Fine-tune.** Training data built and filtered as the training section describes. A pilot fine-tune of each base model that survived M2, then the full run on the best one. Rounds of failure analysis and targeted data until the development score stops improving. GGUF export.
   - Done when: the quantized fine-tuned model beats the baseline on the development set, then passes the golden set once: higher overall and no worse on any case type.
6. **M5: On-phone check.** Run the fine-tuned quantized model on the same phone. Confirm accuracy matches the laptop scores and speed matches the M2 numbers.
   - Done when: there is a go / no-go decision for the Flutter integration.

## Phase 2: voice edits

Once capture passes M5, the same pipeline learns the remaining changes to the existing tree by voice: move, convert, rename, merge and drop. Marking done, rescheduling and handing over are already part of phase 1 (decided 12 Dec 2026). Nothing from phase 1 is rebuilt, because edits are new `action` values in the same output format.

| The user says | Action | What changes |
| --- | --- | --- |
| "Move the card comparison under Finance" | `move` | The node's parent. Its children move with it |
| "Make that subtask a task so I can add subtasks under it" | `convert` | The node's type, and its parent if the new type needs a different one |
| "That project never really ends, make it a stream" | `convert` | Project becomes a stream. Its due date and outcome are cleared after the user confirms |
| "Turn the bills stream into a project, due in March" | `convert` | Stream becomes a project and gains a due date or an outcome |
| "Call it card benefits list instead" | `rename` | The title. The node and its descendants are re-embedded |
| "Those two are the same thing" | `merge` | One node is kept; children and notes are combined |
| "Forget the petrol card idea" | `drop` | Status becomes dropped. Nothing is hard-deleted by voice |

**One input can add and edit together**, so every item carries its own action. Example: *"Add check fuel cashback under the card comparison. And make the petrol one a task, not a subtask."*

```json
{
  "intent": "update",
  "items": [
    {"action": "create", "type": "subtask", "parent_id": "T41",
     "title": "Check fuel cashback",
     "source_span": "check fuel cashback under the card comparison"},
    {"action": "convert", "target_id": "ST12", "to_type": "task",
     "new_parent_id": "P12",
     "source_span": "make the petrol one a task, not a subtask"}
  ]
}
```

**Finding the target.** Picking the right node is the main risk in this phase.

- A named item ("the card comparison") is found by retrieval, the same way captures are.
- "This", "that" and "here" need context. The app sends a `focus` with each request: the node open on screen and the items from the last capture. In the prototype, the test page sends the node selected in the tree view.
- With no clear target, the model asks a clarification question. It never guesses.

**Structure checks (validator).**

- After a move or convert, the type rules still hold for the node and every child.
- A convert that would leave a child with no valid parent type is not applied; the user is asked how to handle the children.
- No node becomes its own ancestor.
- Paths and embeddings are rebuilt for the changed node and all its descendants.

**Safety.** Edits change existing data, so they get stricter handling than captures.

- The review screen shows the affected part of the tree before and after. Nothing changes until the user approves.
- All operations from one input are applied in one transaction, and each is written to the `edit_log` table with the previous state, so any edit can be undone. The table exists from M0.
- Hard deletion stays a manual action with its own confirmation.

**What this phase adds.**

- Contract: the new actions, plus `to_type`, `new_parent_id` and the `focus` input. `target_id` exists from phase 1.
- Store: the new operations in its `save` method.
- Training data: examples for every action, mixed add-and-edit inputs, references with and without focus, and near-duplicate nodes where the wrong target is easy to pick.
- Evaluation: a case type per action, scored with the two update metrics that phase 1 already has.

**M6: Voice edits.** Done when you can restructure a seed tree by voice on the test page, undo any edit, and the edit metrics meet their targets on the quantized model.

## Evaluation

Two test sets judge the model. The development set is run after every change to the model, prompt or retrieval and guides everyday choices. The golden set of at least 500 hand-checked cases is the release gate and is run once per release candidate. The golden set starts mostly synthetic, written in the owner's speaking style. Real samples from his existing dictated chats and from the correction log replace synthetic cases over time, and every score is reported with the share of real cases behind it. A score on mostly synthetic cases is likely to overstate real accuracy. Each case in either set is a seed tree, an input text, and the expected output under the decision rules. Both sets cover the same case types.

| Case type | Example input |
| --- | --- |
| Single item, existing project | "Book the scan for my wife" → task under Baby preparation |
| Ongoing task with no project | "Pay the credit card bill" → task under a stream, not a new project |
| No project or stream fits | "Renew my passport" with nothing related in the tree → task in the Inbox, no new project or stream |
| Repeating task | "Pay the credit card bill every month on the 5th" → stream task with a monthly repeat |
| Project or stream | "I need to keep track of the car's servicing" → new stream; "get the car serviced before the trip" → task or project |
| List of unrelated items | Pregnancy, work, business, bank account in one breath |
| Brain-dump that is one project | The credit card example |
| Subtask under an existing task | "For the card comparison, check fuel cashback first" |
| New project in an existing domain | "Start planning the SIO annual camp" |
| New domain | Something unrelated to every existing area |
| Duplicate | Says a task that already exists |
| Too vague | "Work on my work" |
| Self-correction | "Long-term… no, it's a project" |
| Talk about the app | "I don't know how you'll save this" |
| Dates and contexts | "Call the bank Monday at 11" |
| Reminder | "Remind me at 5pm to send the invoice" |
| Deadline | "The card comparison should be done before Friday" |
| Appointment | "Tomorrow at 2 p.m. the AC serviceman will come" → `starts_at`, calendar bucket |
| Waiting on a person | "Check the update from Mr X next Monday" |
| Task dependency | "After the account is open, apply for the card" |
| Unclear reference | "This should be done before Friday" with nothing to point at |
| Question, not a capture | "What's due on Monday?" → intent `query`, no items |
| Correction to the assistant | "Make it one line it is very big" → intent `feedback`, no items |
| Mark done | "Bank done" → `complete` on the bank task |
| Reschedule | "Let's move the laptop drop to Monday" → `reschedule` with the new date |
| Hand over | "Now it is Faiz's work, I'll follow up tomorrow" → `hand_over`, waiting on Faiz |
| Partly done | "I think 80% is done" → `add_note`, the item stays open |
| Add and update together | "The account is open, and add a task to order the cheque book" → intent `update`, two items |
| Edit request for phase 2 | "Rename the bank task" → intent `update`, no items |
| Right parent missing from candidates | Retrieval misses the project → create new or ask, never a wrong parent |
| Misheard name | "hike" in the transcript → the HYQE project |
| Clarification round | Previous proposal + "it's for the business" → revised proposal |

**Metrics** (targets are starting proposals, revisit after M2)

- Valid output: 100%
- Intent accuracy: 95% or more
- Split accuracy (right number and boundaries of items): 90% or more
- Placement accuracy (right parent and type): 85% or more
- Date field accuracy (right field on the right item): 90% or more
- Wrong new domains: 2% or less
- Duplicates created when the item already exists: 5% or less
- Stated vs suggested tasks kept apart: 90% or more
- Questions asked when the input was clear: 5% or less
- Questions missed when the input needed one: 10% or less
- Right target picked for an update: 95% or more
- Updates applied to a wrong item: 1% or less
- Latency and peak RAM, measured on a real phone in M2 and M5

Scoring compares structure, not wording: parent, type, bucket, dates and people must match, while titles and notes are checked by hand on a sample. All scores come from the quantized GGUF file that would ship, run through llama.cpp with the grammar on. No golden case, and no tree used in one, appears in training data.

A score of 100% is not the target. Some inputs are ambiguous even to a person, and the review screen exists to make the remaining errors cheap to fix.

## Risks and open questions

The biggest risk is that a phone-sized model can't structure long brain-dumps well enough. M2 benchmarks untuned models on a real phone to find that out before any fine-tuning or Flutter work.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A 1.5B–3B model struggles with brain-dumps | Wrong trees, users stop trusting capture | Fine-tune on brain-dump examples; allow slow background processing for long inputs; the review screen catches errors |
| Training labels are inconsistent or wrong | The model learns contradictory behaviour | Written decision rules; the answer is built before the sentence; three filters on every example |
| Synthetic data doesn't sound like real speech | Good eval scores, poor real results | A speech style guide built from real dictated messages; real samples from existing chats and the correction log; speech-style errors added to synthetic inputs; corrections from `capture_log` |
| The model is tuned to the golden set | The release score overstates real accuracy | A separate development set for everyday choices; the golden set runs once per release candidate |
| The model learns to always pick a candidate, or the first one | Wrong parents whenever retrieval misses or ranks badly | Training candidates come from the real retrieval module, include misses and empty trees, and are shuffled |
| The model asks too often | Capture feels slower than typing | Ask-examples are capped in training; unneeded questions are a tracked metric |
| The model invents tasks or IDs | Items the user never said, links to nothing | Per-request grammar limited to candidate labels; `source_span` checked against the input |
| Trained only on captures | Questions and edit requests get filed as tasks | Intent field, with non-capture examples in training |
| The wrong base model is chosen | Weeks spent tuning a model that tops out early | Pilot fine-tune of each candidate before the full run |
| Laptop speed hides phone limits | The model is too slow or too big on phones | M2 benchmarks untuned models on a real mid-range phone; M5 re-checks the fine-tuned model |
| Quantization or a template mismatch lowers accuracy | The shipped model is worse than the tested one | All scores come from the quantized GGUF through llama.cpp, with the training chat template |
| The cloud LLM's terms restrict training on its output | The model can't ship in a paid app | Check the terms before generating any data |
| The speech recognizer mishears names (HYQE as "hike") | Retrieval misses the right project | Aliases on nodes and people; the user can add an alias from the review screen |
| Embeddings miss names (HDFC, L1, SIO) | Wrong or duplicate placements | Hybrid search with FTS5; exact-name rule in the pre-pass |
| The model over-creates domains and projects | A messy tree | Bias toward existing nodes; new domains always need confirmation |
| Model license blocks commercial use | Can't ship in a paid app | Check licenses when picking the base model |
| Prototype schema drifts from Sahai's real data model | Rework when porting | Map the schema to Sahai's existing Flutter data model in M0 |
| Indian English and Malayalam-English mixing | Bad transcripts lead to bad output | Test speech input early; pick a multilingual embedding model |

**Open questions**

Answers dated 12 Dec 2026 were given by the owner in the kickoff session. Where an answer changes the contract or the body of this spec, the body was updated in M0.

- [x] Does Sahai's existing data model match Domain > Project or Stream > Task > Subtask exactly, or can levels nest deeper?

  It matches exactly, with no deeper nesting. The spec is the model, and the prototype uses its own ID scheme. (12 Dec 2026)
- [x] Can a task sit directly under a domain, or is it always inside a project or a stream?

  Always inside a project or a stream. The Inbox stays as the holding place for items that can't be filed yet. (12 Dec 2026)
- [x] Do stream tasks repeat, for example a monthly bill?

  Yes: daily, weekly, monthly or any other interval. Subtasks of a stream task can repeat too. See the time, people and dependencies part of the data model.
- [x] Should tasks inside a project be able to repeat too?

  No. Only stream tasks repeat.
- [x] Should marking done, rescheduling and handing a task to someone move from phase 2 into phase 1? In the owner's real dictated messages, most are updates to existing items and only a few add something new. Changing an item's time and handing it to a person are not in the output contract yet.

  Yes, fully in phase 1. Marking done, rescheduling and handing over get actions in the contract, an `edit_log` table, decision rules and cases in M0, and are trained and scored with capture. The other voice edits (move, convert, rename, merge, drop) stay in phase 2. (12 Dec 2026)
- [x] Do appointments ("tomorrow at 2 p.m. the AC serviceman will come") get their own time field? This and the question above change the database schema and the contract, so both need an answer before M0 fixes the schema.

  Yes: a new `starts_at` field for the event's own time, used with the `calendar` bucket. (12 Dec 2026)
- [x] Which contexts does the owner use, and which words point to each?

  A standard starter list: calls, computer, errands, home, office. Each has trigger words and is stored with the user's tree, so it can change per user. (12 Dec 2026)
- [x] Does a new stream need confirmation, like a new domain?

  No. It is shown as a normal stated item. (12 Dec 2026)
- [x] Which intent does a correction addressed to the assistant get ("make it one line it is very big")?

  A new fifth intent, `feedback`. Phase 1 reports it and saves nothing. (12 Dec 2026)
- [x] How is a partly done task handled ("80% is done")?

  It stays open, and the user's words are added to its notes. No new field. (12 Dec 2026)
- [x] When are the `someday_maybe` and `reference` buckets used, and what happens when the user says a stream is done?
  Buckets only on clear wording ("someday", "for reference"). A stream said to be done changes nothing and the engine asks what was meant. (12 Dec 2026, see `docs/decision_rules.md` sections 10 and 15)
- [ ] What counts as "fits no existing domain" for a new domain? Until decided, a domain is created only when the user asks for a new area in so many words (`docs/decision_rules.md` section 13).
- [x] What counts as a pass for M1, and how far back does "recently completed" reach?
  Every stored ID the expected answer uses must be among the candidates. Recently completed means the last 14 days. (12 Dec 2026)
- [x] Which embedding model, and which runtime?
  Compare three small multilingual models on the development cases and keep the best; run it with ONNX Runtime. The comparison chose multilingual-e5-small. (12 Dec 2026)
- [ ] Is planning a timed day schedule part of this engine, or a separate feature?
- [ ] Which base model: test 1.5B and 3B in M2 and decide from the numbers?
- [x] Which languages at launch: English only, or Malayalam-English mixing?

  English. A few Malayalam words dropped in by the recognizer are treated as noise. The embedding model is still multilingual, so mixing can be added later. (12 Dec 2026)
- [ ] Which mid-range phone is the minimum target for the M2 and M5 benchmarks?
- [ ] Which cloud LLM generates the synthetic data, what's the budget, and do its terms allow training a model for a paid product on its output?
- [x] Where does the prototype run: your laptop or your own server?

  The owner's laptop, as plain Python in a virtual environment. Docker Compose is added in a later milestone. (12 Dec 2026)
- [ ] Which existing dictated chats can be exported as real samples, and how many messages do they hold?
- [ ] Who hand-checks the golden cases and the 5% spot-check samples against the decision rules?

  Answered for hand-written development cases only: every case must pass an automatic check, and the owner reads the judgement calls and a sample of the rest. The golden set and the 5% samples are still open. (12 Dec 2026)

## Path to the Flutter app

The model files, prompt, grammar, schema and golden set carry over unchanged. Only the Python code around them gets rewritten in Dart, one module at a time behind the same interfaces. The STT module is replaced rather than ported: the app uses Android's built-in recognizer. Check which Flutter packages are actively maintained when porting.

| Prototype piece | In the Flutter app |
| --- | --- |
| GGUF model + grammar + prompt | Same files, run through a llama.cpp binding for Flutter |
| Embedding model | Same model, exported to ONNX or GGUF and run on-device |
| SQLite + sqlite-vec + FTS5 | SQLite in Flutter with the vector extension, or ObjectBox vector search |
| `rules.py`, `pipeline.py`, `validate.py` | Ported to Dart, tested against the same golden set |
| Browser speech recognition | Android's on-device `SpeechRecognizer` through a Flutter speech plugin, with auto-restart on pauses |
| Log scheduler | Android local notifications through a Flutter plugin |
| Static review page | Flutter review screen |
| `capture_log` | Local table; uploading corrections is opt-in only |

On the phone, models load only when the capture screen opens and unload after about 30–60 seconds idle. Model files download after install, not inside the APK. Phones that can't run the model save the raw text to the Inbox for manual sorting.
