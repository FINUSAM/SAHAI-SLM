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

## A shorter answer format (speed step)

Added after the baseline, with the owner's agreement, to see how much of the time the answer
format costs. Most of a JSON answer is keys, quotes and brackets, and writing the answer is the
slow part (see "Speed"). So the placer got a second raw format, one line per item
(`modules/placer/compact.py`, chosen with `format: compact` in `config.yaml`):

```
+ task "call the bank Monday at 11" C5 "Call the bank" start=T1
done "electricity bill done" C3
hand "give the brochure work to Ajmal" C4 to=P1 follow=T1
end
```

The output contract, the validator and the scoring are unchanged: the placer maps these lines to
the same proposal as the JSON. Only what the model writes changes.

| Model, one pass | Format | Cases passed (of 132) | Median s | 95th percentile s | Median answer tokens |
| --- | --- | --- | --- | --- | --- |
| Granite 4.2 3B | JSON | 41 | 37 | 53 | 112 |
| Granite 4.2 3B | compact | 32 | 16 | 31 | 29 |
| SmolLM3-3B | JSON | 33 | 19 | 28 | 88 |
| SmolLM3-3B | compact | 33 | 10 | 36 | 29 |

**What it shows**

- **Answers are a quarter of the length and the median time halves**, for both models.
- **SmolLM3 keeps its score**: it loses 19 cases and wins 19. It gains on mark done (6 to 10),
  deadlines, reminders and repeats, and loses on placing new items.
- **Granite loses 9 cases.** Its losses are mostly placement and extra items: it adds a second
  item from the same words, for example a reschedule and then a "done" on the same task. A
  validator rule that drops such repeats was tried on the stored answers: it would have gained
  one case, so it was not added (it would also have needed a new flag code in the contract).
- **The long tail is the model padding**, not the format: the slowest compact answers (200 to
  310 tokens) are lists of extra items. A fine-tuned model that has learned when to stop should
  not do this.

**How the format got here.** Three full runs; each fix came from reading the failures.

| Version | Granite | SmolLM3 | What was wrong, and the fix |
| --- | --- | --- | --- |
| 1 | 20 | 20 | The intent was written first. The model wrote "capture" and then a correct "done" line, which did not match it, so the line was lost. Now the intent follows from the lines |
| 1 | | | Update quotes copied the item's title ("Pay electricity bill") instead of the user's words, so the validator turned them into questions. Now the grammar allows a quote only as a run of the user's words |
| 2 | 31 | 30 | The item count was written first; the model guessed too high and padded. The count is gone; an `end` line closes the answer |
| 2 | | | Titles copied candidate paths ("HYQE > App store launch"), because the request shows a label followed by a quoted path. In an update line no quote follows the label now, and a title cannot contain ">" |
| 3 | 32 | 33 | (current) |

A small model follows JSON better than a format it has seen only in six examples, which is
probably why Granite still trails. Fine-tuning teaches the format directly, so the gap should
narrow in M4; that is a hypothesis, not a measurement.

**Decision for now.** `config.yaml` stays on JSON, which gives the best untuned score
(Granite, 41). The compact format stays in the code, and M4 should train in it, since on a
phone it is the difference between about 30 and about 120 tokens per answer; the M4 trial
should keep JSON as a check on one model. The phone kit still uses the JSON answer lengths
(`sizes.env`), the worse case; its report gives tokens per second, from which the compact
times follow.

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

- **Train in the compact format** (see "A shorter answer format"), with JSON kept as a
  check on one model in the trial.
- **Drop `bucket` from the model's raw output.** The validator now sets it, except for
  "someday" and "reference", which could become a yes-or-no flag. Shorter answers, one less
  thing to learn.
- **Let the rules module say which field each date belongs in.** "By Friday" is a deadline,
  "remind me" a reminder, "check with him Monday" a follow-up, a day with no cue word an
  appointment (decision rules section 7). The rules module already finds these words. If each
  date label carried its field, the model would only attach it, which is the spec's own rule
  for dates. This changes the prompt, not the output contract.

These change the prompt or raw format, so they are better made together with the M4 training
data than now.
