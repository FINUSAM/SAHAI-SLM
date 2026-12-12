# Decision rules (v0 draft)

These rules define the correct output for any input. Every training label, development case and
golden case must follow them. When a rule changes, the examples it affects are regenerated.

Status: v0, written from the design discussions. Rules marked **(proposed)** are defaults that
were never discussed one by one. On 12 Dec 2026 the owner accepted all of them for M0 without
reading each. The marks stay, so any of them can still be changed; the cases a changed rule
affects are then redone.

## 1. Intent

Decide the intent of the whole input first.

| Intent | When | Output |
| --- | --- | --- |
| `capture` | The input only adds new things to do, track or remember | New items |
| `update` | The input changes things that already exist, alone or together with new things | Update items for done, reschedule, hand over and progress (section 15), plus any new items. No items when it asks only for a phase 2 edit: move, rename, convert, merge, drop |
| `query` | The input asks about what exists ("what's due Monday") | No items |
| `feedback` | The input corrects the assistant's last answer ("make it one line it is very big") | No items |
| `unclear` | No action can be identified, or the only reference is "this" or "that" with nothing to point at | No items, one clarification question |

- An input that both adds and updates has intent `update`, and every part gets its own item.
- A phase 2 edit inside a mixed input is left out. The rest of the input is handled as usual.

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
- A new domain always needs the user's confirmation. A new stream does not: it is a normal
  stated item, like a new project.

## 4. Existing or new

1. If retrieval returns an item that means the same thing, the output is `duplicate_of`. Nothing is created.
2. If a new item belongs under a retrieved project, stream or task, use it as the parent.
3. If the right parent is not among the candidates, create the parent or ask. Never attach to a
   wrong parent because it was the closest one offered. Create it when the user named or
   described the parent, so its type and domain are clear. Ask when either is unclear. **(proposed)**
4. A name the recognizer got wrong still counts as a match when an alias maps it ("hike" is HYQE).
5. Done and dropped items are not parents for new work, unless the user names them.

## 5. Stated or suggested

- **Stated**: the user said it. `is_suggested` is false and `source_span` quotes the words.
- **Suggested**: the user did not say it, but it is a likely next step. `is_suggested` is true.
  It is shown unticked and never saved without approval.
- At most two suggested items per project. None for single tasks. **(proposed)**
- Never suggest something that only restates the project's outcome.
- **Moving an existing item.** When the user mentions an existing item while describing a new
  project, but does not ask to move it, the output is a `link_existing` item with
  `is_suggested` true and a `source_span` that quotes the mention. This is the one case where a
  suggested item has a `source_span`. It counts towards the limit of two. When the user asks
  for the move ("put the bank task under this"), `is_suggested` is false.

## 6. When to ask

Ask one short question when:

- The item is too vague to act on ("work on my work"). It goes to the Inbox with a question.
  This holds even when the area is clear: "I have work on the pregnancy" names no action, so it
  goes to the Inbox, not under Baby preparation. The question may name the likely parent.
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
| an appointment: something that happens at a set time ("the AC serviceman will come at 2 p.m.") | `starts_at` |
| a day or time with none of the wording above ("call the bank Monday at 11") | `starts_at` **(proposed)** |
| "today" with no other wording | a hint only; no field is set **(proposed)** |

- A reminder or follow-up with a date but no time uses 09:00. The rules module's hint is the
  date alone, because it runs before the field is chosen. The 09:00 is added after the model
  has put the date in `remind_at` or `follow_up_at`. In `due` and `defer_until` it stays a date.
- "Next Monday" is the first Monday after today.
- "By Wednesday" and "before Wednesday" both set `due` to that Wednesday. **(proposed)**
- An hour with no "a.m." or "p.m." is read as: 7 to 11 in the morning, 12 as noon, 1 to 6 in
  the afternoon. The review screen shows the exact time. **(proposed)**
- An item with `starts_at` has the `calendar` bucket. `starts_at` keeps a date without a time
  when no time was said.
- When the user says only a time ("at 5 pm"), a new item gets today's date. In a reschedule
  the item keeps its own day and only the time changes (section 15).
- A date belongs to the nearest item it was said with. If that is ambiguous, ask.
- `remind_at` is never after `due`. A `due` with no time counts as the end of that day. No time
  is in the past.

## 8. Repeats

- Only tasks and subtasks inside a stream repeat. A repeat said about a project task is an
  error: the item is created without the repeat and a question asks whether it belongs in a stream. **(proposed)**
- A repeating task with no stream to hold it goes to the Inbox without the repeat, and a
  question asks which stream it belongs in. A stream is not created just to hold it. **(proposed)**
- The rules module produces the repeat rule. `due` is set to the next occurrence.
- A repeat with no day or time starts from the day it was said.
- Bills count the next date from the due date. Maintenance-style tasks ("service the car every
  6 months") count from the day they were actually done. **(proposed)** The item says which
  with `repeat_from`: `due` or `completion`. Left out means `due`.

## 9. People and waiting

- "Check the update from X", "waiting for X", "X will send …" make the item `waiting_for`, with
  `waiting_on` set to the person and `follow_up_at` set if a date was given.
- A person not in the people list is proposed as a new person and needs confirmation. The
  person goes in `new_people`, and the item points at them with `waiting_on_ref`.
- "After A is done, do B" sets `blocked_by` on B. If B already exists and A is the new item, the
  new item uses `blocks`. If both are new, B uses `blocked_by_ref`.
- A task has one blocker at most. A new link never replaces a blocker that is already stored.

## 10. Structure rules

- Subtask under task. Task under project, stream or Inbox. Project and stream under domain. Domain at the top.
- A stream has no `due` and no `outcome`, and is never marked done.
- A project can be marked done. Marking a repeating task done moves it to its next date.
- `gtd_bucket`: a domain and a stream have none. A project's is `project`. For a task or
  subtask the first that applies wins: `waiting_for` under section 9; `calendar` when it has
  `starts_at`; `inbox` when it is filed in the Inbox; otherwise `next_action`. **(proposed)**
- `someday_maybe` and `reference` are used only on clear wording, and then replace
  `next_action` or `inbox`. "Someday", "maybe one day", "at some point" give `someday_maybe`.
  "Note that", "for reference", "just so I remember" give `reference`: something to keep, not
  to do. Without such words neither is used. (owner, 12 Dec 2026)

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

These have no rule yet. Raise them with the owner; do not invent a rule.

- **New domain.** Section 3 says a new domain is for something that "fits no existing domain",
  with no test for what counts as a reasonable fit. Until there is one, a domain is created only
  when the user asks for a new area in so many words.

The points the owner decided on 12 Dec 2026 (appointments, marking done, rescheduling, handing
over, partly done, new streams, contexts, corrections to the assistant, tasks under a domain,
unused buckets, completing a stream) now have rules in sections 1, 3, 7, 10, 15 and 16.

## 14. Clarification rounds

The model gets the previous proposal and the user's answers, and returns a full revised proposal.
**(proposed)**

- Refs stay the same. An item the answer does not touch comes back unchanged.
- An answered question is removed. The item it was about is updated: parent, type, title or
  bucket, as the answer decides.
- If the answer adds something new, it becomes a new item with the next free ref.
- A `source_span` may quote the answer as well as the original input.
- If the answer does not settle the question, the item stays as it was and the question is not
  asked again. The review screen is where the user fixes it.

## 15. Updates to existing items

An update changes an item that is already in the tree. It names the item with `target_id` and
quotes the user in `source_span`. An update is never suggested.

| The user says | Action | Result |
| --- | --- | --- |
| "bank done", "the domain is done" | `complete` | The item is done |
| "let's move the laptop drop to Monday" | `reschedule` | One time field gets the new date |
| "now it is Faiz's work, tomorrow there should be a follow-up" | `hand_over` | The item waits on that person |
| "80% is done, 20% is remaining" | `add_note` | The item stays open; the progress goes into its notes |

- **Finding the target.** The target is a retrieved item that means the same thing as what the
  user named. If two items fit equally, or nothing does, ask. Never guess a target: a wrong
  update changes the user's data.
- **Done.** A project, task or subtask can be completed. Completing a repeating task logs the
  completion and moves it to its next date. "Still pending" or "not done yet" about an open item
  changes nothing, so it produces no item.
- **Completing a stream.** A stream cannot be done. "Money admin is done" changes nothing: the
  intent is `unclear`, and one question asks whether a task in it was finished or the whole area
  should be closed. Closing a stream is a manual action. (owner, 12 Dec 2026)
- **Partly done.** A share of the work ("80% done", "almost done") is not done. The output is
  `add_note` with the progress in a few words, and nothing else changes.
- **Reschedule.** The field that changes is the one the user names ("move the reminder", "move
  the follow-up"). If the user names none, it is the time field the item already has. If the
  item has several or none and the wording does not decide it, the wording table in section 7
  applies; if that does not decide it either, ask. **(proposed)**
- **Reschedule to a time only.** "Move it to 2 p.m." keeps the item's own day and changes the
  time.
- **Hand over.** The item gets `waiting_on`, or `waiting_on_ref` and an entry in `new_people`
  when the person is not in the people list. A date said with it ("I'll check tomorrow") goes in
  `follow_up_at`. The bucket becomes `waiting_for`.
- **Update or new item.** If the item the user talks about exists, the output is an update, even
  when the wording sounds like a new request ("remind me tomorrow at 10 instead" about a task
  that already has a reminder). If it does not exist, it is a new item under sections 3 and 4.
- **Several updates in one message** each get their own item.

## 16. Contexts

A context says where or with what an action is done. Each user has a list of contexts with
trigger words; the starter list is calls, computer, errands, home and office.

- The rules module finds trigger words ("call", "phone", "ring" point to calls) and offers the
  context as a hint. The model never invents a context.
- Attach the context when the trigger word describes how the action is done: "call the bank"
  is a call. Leave it off when the word is only the thing acted on: "buy a phone" is not a call.
- A context goes on tasks and subtasks only, one per item, on the item the word was said with.
