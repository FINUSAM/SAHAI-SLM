# Decision rules (v0 draft)

These rules define the correct output for any input. Every training label, development case and
golden case must follow them. When a rule changes, the examples it affects are regenerated.

Status: v0, written from the design discussions. The owner has not reviewed every rule yet.
Rules marked **(proposed)** are defaults that were never explicitly agreed; confirm or change
them in M0.

## 1. Intent

Decide the intent of the whole input first.

| Intent | When | Output |
| --- | --- | --- |
| `capture` | The input adds at least one new thing to do, track or remember | Items |
| `update` | The input only changes things that already exist: done, move, rename, reschedule | Phase 1: no items. Phase 2: edit items |
| `query` | The input asks about what exists ("what's due Monday") | No items |
| `unclear` | No action can be identified, or the only reference is "this" or "that" with nothing to point at | No items, one clarification question |

An input that both adds and edits is `capture` in phase 1 (the edits are ignored and reported)
and `update` with mixed items in phase 2. **(proposed)**

## 2. Splitting

1. One item per distinct outcome or action. "Pregnancy, work, business, bank account" is four items.
2. A long explanation about one goal is one project, not a list. Reasons, background and use
   cases go into the project's `notes`. They never become tasks.
3. Self-corrections: the last version wins. "Monday, no wait, Tuesday" means Tuesday.
4. Talk about the app ("I don't know how you'll save this") is dropped. A hint inside it
   ("maybe this is a project") may guide the type but is not saved.
5. Fillers and repeated words are ignored.

## 3. Choosing the type

Apply the first test that matches.

| Test | Type |
| --- | --- |
| It has a finish line and needs more than one step | `project` |
| It is ongoing with no finish line (bills, maintenance, admin) | `stream` |
| It is one action | `task` |
| It is one step of a task that already exists or is created in the same output | `subtask` |
| It is a whole new area of life or work that fits no existing domain | `domain` |

- A task that belongs to no project goes under the best-matching stream.
- If no project or stream fits, the task goes to the Inbox. Do not create a project just to hold one task.
- A new project needs an `outcome`: one sentence describing "done".
- A new domain is rare. Prefer an existing domain when one is a reasonable fit.

## 4. Existing or new

1. If retrieval returns an item that means the same thing, the output is `duplicate_of`. Nothing is created.
2. If a new item belongs under a retrieved project, stream or task, use it as the parent.
3. If the right parent is not among the candidates, create the parent or ask. Never attach to a
   wrong parent because it was the closest one offered.
4. A name the recognizer got wrong still counts as a match when an alias maps it ("hike" is HYQE).
5. Done and dropped items are not parents for new work, unless the user names them.

## 5. Stated or suggested

- **Stated**: the user said it. `is_suggested` is false and `source_span` quotes the words.
- **Suggested**: the user did not say it, but it is a likely next step. `is_suggested` is true.
  It is shown unticked and never saved without approval.
- At most two suggested items per project. None for single tasks. **(proposed)**
- Never suggest something that only restates the project's outcome.

## 6. When to ask

Ask one short question when:

- The item is too vague to act on ("work on my work"). It goes to the Inbox with a question.
- Two parents are equally plausible, or it is unclear which of the user's businesses or areas is meant.
- "This", "that" or "it" has nothing to point at.
- A person is named who is not in the people list and the name could be a mishearing of one who is.

Do not ask when a sensible default exists and the review screen will show it (a missing time,
a missing day in a repeat). One question per item at most. Asking is a cost: when in doubt
between asking and a safe default, take the default.

## 7. Dates and times

The rules module resolves every time phrase. The model only chooses the field and the item.

| Wording | Field |
| --- | --- |
| "remind me at / on …" | `remind_at` |
| "by", "before", "due", "deadline", "should be done before …" | `due` |
| "check with X on …", "follow up on …" | `follow_up_at` |
| "not before …", "start after …", "from January" | `defer_until` |
| "today" with no other wording | a hint only; no field is set **(proposed)** |

- A reminder or follow-up with a date but no time uses 09:00.
- "Next Monday" is the first Monday after today.
- A date belongs to the nearest item it was said with. If that is ambiguous, ask.
- `remind_at` is never after `due`. No time is in the past.

## 8. Repeats

- Only tasks and subtasks inside a stream repeat. A repeat said about a project task is an
  error: the item is created without the repeat and a question asks whether it belongs in a stream. **(proposed)**
- The rules module produces the repeat rule. `due` is set to the next occurrence.
- A repeat with no day or time starts from the day it was said.
- Bills count the next date from the due date. Maintenance-style tasks ("service the car every
  6 months") count from the day they were actually done. **(proposed)**

## 9. People and waiting

- "Check the update from X", "waiting for X", "X will send …" make the item `waiting_for`, with
  `waiting_on` set to the person and `follow_up_at` set if a date was given.
- A person not in the people list is proposed as a new person and needs confirmation.
- "After A is done, do B" sets `blocked_by` on B. If B already exists and A is the new item, the
  new item uses `blocks`.

## 10. Structure rules

- Subtask under task. Task under project, stream or Inbox. Project and stream under domain. Domain at the top.
- A stream has no `due` and no `outcome`, and is never marked done.
- A project can be marked done. Marking a repeating task done moves it to its next date.

## 11. Titles and notes

- Titles start with a verb and stay under about eight words: "List the benefits of each card".
- Titles use the correct name, not the misheard one: "HYQE", not "hike".
- Project titles name the outcome or the piece of work: "One card or account per purpose".
- Notes keep the user's facts and numbers. They do not add facts the user did not give.

## 12. Tie-breakers

When two rules conflict, the earlier one in this list wins.

1. Never invent: no item, date, person or ID the input and the candidates do not support.
2. Prefer an existing node over a new one.
3. Prefer the smaller structure: a task over a project, the Inbox over a new stream.
4. Prefer a safe default over a question, and a question over a guess that changes existing data.

## 13. Open points

These came up in real usage and have no rule yet. Raise them with the owner; do not invent a rule.

- **Appointments.** "Tomorrow at 2 p.m. the AC serviceman will come" is an event at a fixed time.
  The contract has `due` and `remind_at` but no field for an event's own time.
- **Rescheduling.** "Move it to 2 p.m." changes an existing item's time. Phase 2 has `move`
  (change parent) but no action for changing a time.
- **Handing over.** "Now it is Faiz's work, I'll just follow up" turns an existing task into a
  waiting-for item. There is no edit action for that yet.
- **Partly done.** "80% is done" has no representation. Today the item simply stays open.
- **New streams.** A new domain needs confirmation. Whether a new stream does is undecided.
