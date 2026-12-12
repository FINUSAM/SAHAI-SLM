# M2 results: baseline models

Three untuned models, run through the whole pipeline on the 132 development cases: rules
module, retrieval (multilingual-e5-small), the prompt with 6 worked examples, the per-request
grammar, and the validator. Every run is stored in `results/m2/` with each case's proposal,
flags, checks and timing. Regenerate the tables with `make m2-report`.

M2's "Done when" asks for three things:

| Part | State |
| --- | --- |
| A baseline development score for each case type | Done: the tables below |
| Models too slow for the phone are dropped | Waiting for the phone: the kit is ready and checked on this machine (see "Speed") |
| The pass count is chosen | One pass. Two passes changed 7 answers of 132, fixed none, and cost 19% more time |

## Scores

A case passes only when every check is right: intent, number of items, each item's action, type
and place, bucket and other fields, dates, people, stated or suggested, and questions. Wording
is not scored.

"With the current validator" is the score after `eval/revalidate.py` checked the stored answers
again with the validator as it stands: it was improved while the runs were under way (see
"Validator changes during M2"). The model was not run again.

| Model | Size | Passed as run | With the current validator |
| --- | --- | --- | --- |
| Granite 4.2 3B, one pass | 3B, 2.24 GB file | 33 | **41** |
| Granite 4.2 3B, two passes | | 41 | 41 |
| SmolLM3-3B, one pass | 3B, 1.92 GB file | 31 | 33 |
| Qwen3-1.7B, one pass | 1.7B, 1.28 GB file | 28 | 30 |

### By case type (with the current validator)

| Case type | Cases | Granite 3B | Granite 3B, 2 passes | Qwen3 1.7B | SmolLM3 3B |
| --- | --- | --- | --- | --- | --- |
| Single item, existing project | 13 | 9 | 9 | 7 | 7 |
| Ongoing task with no project | 10 | 8 | 8 | 4 | 4 |
| No project or stream fits | 1 | 1 | 1 | 1 | 1 |
| Repeating task | 4 | 3 | 3 | 1 | 1 |
| Project or stream | 2 | 1 | 1 | 0 | 1 |
| List of unrelated items | 3 | 0 | 0 | 0 | 0 |
| Brain-dump that is one project | 2 | 0 | 0 | 0 | 0 |
| Subtask under an existing task | 5 | 0 | 0 | 0 | 1 |
| New project in an existing domain | 3 | 1 | 1 | 1 | 1 |
| New domain | 1 | 1 | 1 | 0 | 1 |
| Duplicate | 11 | 0 | 0 | 0 | 2 |
| Too vague | 2 | 0 | 0 | 0 | 0 |
| Self-correction | 2 | 0 | 0 | 0 | 0 |
| Talk about the app | 1 | 1 | 1 | 1 | 0 |
| Dates and contexts | 2 | 0 | 0 | 1 | 1 |
| Reminder | 2 | 1 | 1 | 0 | 0 |
| Deadline | 3 | 1 | 1 | 0 | 0 |
| Appointment | 3 | 0 | 0 | 1 | 0 |
| Waiting on a person | 5 | 2 | 2 | 2 | 0 |
| Task dependency | 3 | 0 | 0 | 0 | 0 |
| Unclear reference | 2 | 0 | 0 | 0 | 0 |
| Question, not a capture | 1 | 0 | 0 | 0 | 1 |
| Correction to the assistant | 1 | 0 | 0 | 0 | 0 |
| Mark done | 17 | 3 | 3 | 7 | 6 |
| Reschedule | 7 | 5 | 5 | 0 | 3 |
| Hand over | 8 | 0 | 0 | 0 | 0 |
| Partly done | 2 | 1 | 1 | 1 | 0 |
| Add and update together | 2 | 0 | 0 | 0 | 0 |
| Edit request for phase 2 | 1 | 0 | 0 | 0 | 0 |
| Right parent missing from candidates | 2 | 0 | 0 | 0 | 0 |
| Misheard name | 9 | 3 | 3 | 3 | 3 |
| Clarification round | 2 | 0 | 0 | 0 | 0 |
| **All** | 132 | **41** | **41** | **30** | **33** |

### By check (share of cases right)

| Check | Granite 3B | Granite 3B, 2 passes | Qwen3 1.7B | SmolLM3 3B |
| --- | --- | --- | --- | --- |
| Output matches the contract | 100% | 100% | 100% | 100% |
| Intent | 75% | 75% | 76% | 76% |
| Number of items | 88% | 88% | 78% | 88% |
| Action, type and place | 40% | 40% | 31% | 38% |
| Bucket, context, links, repeat | 36% | 36% | 28% | 33% |
| Dates | 35% | 35% | 27% | 32% |
| People | 40% | 40% | 30% | 36% |
| Stated or suggested | 40% | 40% | 30% | 38% |
| Questions | 93% | 93% | 83% | 94% |

The grammar did its job: every answer of every model matched the contract, and no model could
write an ID, date or repeat it was not offered. Only Qwen3 ever needed the retry (3 cases), and
those 3 went to the Inbox.

## What the untuned models get wrong

Most failures are a wrong action, not a wrong place. For each action the expected answers use,
in how many cases the model used it at all (one pass):

| Action | Cases that need it | Granite 3B | SmolLM3 3B | Qwen3 1.7B |
| --- | --- | --- | --- | --- |
| create | 79 | 77 | 55 | 72 |
| duplicate_of | 14 | 0 | 5 | 0 |
| complete (mark done) | 19 | 4 | 13 | 8 |
| reschedule | 8 | 7 | 6 | 5 |
| hand_over | 8 | 0 | 0 | 0 |
| add_note | 2 | 1 | 0 | 2 |
| link_existing | 1 | 0 | 0 | 0 |

1. **Everything becomes a new task.** "I booked the eye test" becomes a new task "Book the eye
   test" instead of marking the existing one done. "I need to renew the car insurance" becomes
   a second copy of a task that already exists. "Faiz will handle the printer" becomes a new
   task instead of a hand-over. Duplicates and hand-overs are almost never recognised.
2. **The date goes in the wrong field.** "Call the bank Monday at 11" is an appointment
   (`starts_at`), but Granite wrote a follow-up. "Move the exporter install to Monday" moved
   the follow-up date instead of the deadline. Granite got the right field for 2 of 6 expected
   `starts_at` values and 8 of 13 `due` values.
3. **Subtasks become tasks.** No model filed a step under an existing task (0 to 1 of 5).
4. **Extra items.** "The exporter install is done, the hospital checkup booking is still
   pending" adds a new task for the checkup, which already exists and needs nothing.
5. **Look-alike places.** "Log shipping … firewall logs" went to the wrong one of two similar
   projects; "hi Q website relaunch" went to a stream instead of the project.
6. **Contexts are rarely attached** even when the rules module offers one ("call" → calls).

What the models do well: one new item in an existing project or stream (Granite: 17 of 23),
repeats (the rules module resolves them; Granite attached 3 of 4), and asking a question only
when one is needed (83% to 94%).

These are the failure groups the M4 training data has to cover. They are judgements about the
user's existing items, which is what the fine-tune is for.

## One pass or two

Granite 4.2 3B, the best one-pass model, was run again with two passes: split the message,
retrieve for each part as well as the whole, then propose once.

| | One pass | Two passes |
| --- | --- | --- |
| Cases passed | 41 | 41 |
| Answers that changed | | 7 of 132, none from fail to pass or back |
| Median seconds per case on this machine | 37 | 44 |
| 95th percentile seconds | 53 | 70 |

Two passes most likely add nothing here because retrieval on the whole message already finds
every item an answer needs (M1: 132 of 132), so retrieving again for each part has little to
add. The two-pass times include one case (c21, 503 s) slowed by a build running at the same
time; the median is not affected. **One
pass is chosen.** If real brain-dumps turn out longer than the development cases and retrieval
starts to miss, this is worth measuring again; the code stays (`passes: 2` in `config.yaml`).

## Speed

**On this machine** (4 CPU cores, no GPU), one pass, with the fixed part of the prompt cached:

| Model | Median seconds per case | 95th percentile | Median answer tokens |
| --- | --- | --- | --- |
| Granite 4.2 3B | 37 | 53 | 112 |
| SmolLM3-3B | 19 | 28 | 88 |
| Qwen3-1.7B | 20 | 66 | 107 |

**The phone kit, run on this machine** as a check (`REPS=1`; this is not a phone). Seconds are
for the 95th-percentile request and answer of the development runs (`bench/phone/sizes.env`):

| Model | Load (s) | Peak memory (GB) | Cold request (s) | Warm request (s) | Warm, two passes (s) |
| --- | --- | --- | --- | --- | --- |
| Granite 4.2 3B | 1.0 | 4.28 | 84 | 41 | 49 |
| Qwen3-1.7B | 33 | 2.51 | 63 | 44 | 48 |
| SmolLM3-3B | 51 | 3.99 | 53 | 22 | 27 |

Three things this shows:

1. **The answer, not the prompt, is the slow part.** With the fixed part cached, reading the
   request takes 5 to 13 s here; writing the answer takes the rest, at 6.6 to 9.2 tokens a
   second. Qwen3's warm time is high because its longest answers are long (356 tokens at the
   95th percentile, against 128 for SmolLM3).
2. **No model meets the proposed bar of 10 s, even on this machine.** A mid-range phone is
   unlikely to be faster than 4 laptop cores. A 100-token answer at about 8 tokens a second is
   already over 10 s. So either the bar moves, or the answers get much shorter (see "Proposed
   for M4"), or both. This needs the owner's decision; it is in the report.
3. **Peak memory counts the model twice.** llama.cpp makes a faster copy of the weights
   ("repack") while the original file stays mapped: Granite peaks at 4.28 GB with it and
   2.26 GB without (`--repack 0`). The phone run should be done both ways
   (`EXTRA="--repack 0"`) to see what the copy costs in memory and buys in speed there.

Load times here depend on whether the file was already in the disk cache (Granite's was), so
they say little about the phone.

**On a phone:** not measured yet. The spec drops any model too slow for a mid-range Android
phone, and that needs a real phone. The kit is in `bench/phone/`: it measures load time, a cold
request, a warm request and peak memory with prompts of the real length (`sizes.env`, from
these runs), and `make bench-report` turns its output into the table. It was checked end to end
on this machine.

The bar proposed before these numbers, since the spec gives none: a warm request under 10
seconds, and peak memory under 2.5 GB on a phone with 8 GB. The laptop check above suggests
10 seconds cannot be met by any of these models in their current form.

## Which models go on to M4

All three stay in until the phone numbers are in, because none can be dropped on speed without
them. On score, Granite 4.2 3B leads clearly (41 against 33 and 30), but the spec picks the base
model by a pilot fine-tune of each model that survives the phone benchmark, because untuned
scores do not predict tuned ones well. So the ranking above is recorded, not acted on.

Granite is also the slowest and largest of the three (2.24 GB file, about twice the time of the
other two here). If the phone bar drops it, SmolLM3-3B is the next choice.

## Validator changes during M2

Made while the runs were under way; `eval/revalidate.py` scored every run again with them.

| Change | Effect on the scores |
| --- | --- |
| A new person nothing waits on is dropped; a "new" person whose name is already known becomes the known person | Qwen3 +1 |
| A task's bucket is set from its other fields (decision rules section 10), not taken from the model | Granite +8, SmolLM3 +2, Qwen3 +1 |

Both are rules the decision rules already state, so they belong in code, not in the model.

## Proposed for M4 (not done)

- **Shorter answers.** Answer tokens dominate the time (see "Speed"). Shorter keys, no
  `source_span` repeated in full where a start and end would do, and fewer optional fields
  would all cut them. To be measured against accuracy, since `source_span` is the model's
  evidence.
- **Drop `bucket` from the model's raw output.** The validator now sets it, except for
  "someday" and "reference", which could become a yes-or-no flag. Shorter answers, one less
  thing to learn.
- **Let the rules module say which field each date belongs in.** "By Friday" is a deadline,
  "remind me" a reminder, "check with him Monday" a follow-up, a day with no cue word an
  appointment (decision rules section 7). The rules module already finds these words. If each
  date label carried its field, the model would only attach it, which is the spec's own rule
  for dates. This changes the prompt, not the output contract.

Both would change the prompt or raw format, so they are better made together with the M4
training data than now.
