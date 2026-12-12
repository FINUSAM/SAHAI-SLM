# Speech style guide (v0)

How the owner speaks to a task assistant, and what the speech recognizer does to it. Written
from his real dictated messages over several days. Synthetic inputs for training and testing
must follow this guide. Names of other people and all phone numbers in the examples below are
invented.

Status: v0, from about 16 task-management messages and about 25 design-discussion messages. Add
to it as more real samples arrive.

## What the text looks like

- Sentences run on, joined by "so", "and", "because", "but yeah". Full stops appear where the
  recognizer guesses them, often in the wrong place.
- Capitals and commas are the recognizer's. Do not rely on them.
- Fillers: "yeah", "yep", "so yeah", "I think", "maybe", "like", "what do we say", "and all that",
  "these kinds of things", "that's it", "that should be it".
- Self-corrections in the middle of a thought: "from 1 p.m. I mean from 12 p.m. to 2 p.m.",
  "a long-term, not a long-term thing, maybe this is a project".
- Thinking aloud before the point: reasons first, the actual request last.
- Talk addressed to the assistant: "I don't know how you will save this", "give me today's
  this", "you can also add one more task".
- Lengths vary a lot. Many messages are 3 to 10 words. Some are 80 to 200 words.
- Times are spoken loosely: "2 p.m.", "12th morning", "early morning, maybe like 7 a.m.",
  "tomorrow", "Monday", "after work", "once I reach home".
- Typed messages also occur. They are short and terse: "Bank done", "Sami call again at 2pm today".

## What the recognizer gets wrong

Unusual names and short words are the usual victims. The same name can come out differently
each time.

| Said | Heard | Kind of error |
| --- | --- | --- |
| HYQE | hike, Haiku | Unusual name becomes a common word |
| PIH | PAH | Letters of an abbreviation change |
| follow-up | for loop | Common phrase becomes a different phrase |
| pending | pinning | Near-homophone |
| a contact's first name | the same name with one consonant changed | Proper name drift |
| a local place or shop name | two or three different spellings across messages | Proper name drift |
| English sentence | a few Malayalam words dropped into the middle | Language switch by mistake |

Rules for synthetic data:

- Give every synthetic user two or three names that the recognizer mangles, and use two
  different manglings of the same name within one user's examples.
- Put the mangled word where it matters: in the name of the project or person the item must attach to.
- About one input in five should contain at least one recognizer error. **(proposed rate)**
- Sometimes a mangled word makes the input truly ambiguous. The correct output is then a
  question, not a guess.

## What the messages are for

In the real planning chats, most messages change things that already exist. New items are the
minority.

| Kind of message | Rough share | Example in his style |
| --- | --- | --- |
| Status update: something is done or partly done | about a third | "the domain is done card bill is still for pending volunteer list is done" |
| Reschedule: move an item to another time or day | about a quarter | "let's move the laptop drop to Monday" |
| New task or event | about a fifth | "tomorrow at 2 p.m. AC serviceman will come" |
| Hand-over: someone else will do it, he follows up | a few | "now it is Faiz's work so that should not be with me but tomorrow there should be a follow-up" |
| Correction to the assistant | occasional | "make it one line it is very big" |
| Brain-dump that is a project | rare | the cards and accounts message, about 200 words |

Several kinds often arrive in one message: "both card payments done Sami I'll call tomorrow CMS
is done I have given some things to do for Faiz".

Two habits to reproduce:

- **The update is buried.** A long message explains why something was not done, and the actual
  change ("I'll do it after reaching home") is one clause in the middle.
- **Partial completion.** "It is done actually, but yeah, I think maybe 80% is done, 20% is
  remaining." The item is not done.

## Worked examples in his style

Short commands:

```
move the follow-up to 2 p.m.
bank done
tomorrow at 2 p.m. AC serviceman will come
let's move the laptop drop to Monday
call 9 AM car service
```

A buried update with a self-correction:

```
card bill I'm going home now after work so once I reach home I'll be doing the card bill so yep
I did not do that because it is not an easy payment I need to check what is this payment for
and I might need to call some people to get their payments and all that so that is why I did
not pay that but yeah I'll go home and do this
```

A reschedule with thinking aloud and a recognizer error:

```
I think I can start the day a bit early maybe I don't know when I'll wake up but let's
reschedule tomorrow because from 1 p.m. I mean from 12 p.m. to 2 p.m. I have mosque because
it's Friday so hike testing I'll be able to do it early morning maybe like 7 a.m.
```

A brain-dump that is one project:

```
another task I'm trying to find out I have like 5 credit cards 3 bank accounts I'm going to
take one more bank account and I have some use cases I mean some expenses that I have that is
one is my business expense my petrol expense one card I'll be giving my family my father will
be taking care of that there will be splits so everything gets mixed up and I don't seem to
remember what's happening so first I need to list out all the benefits of each card so that
should be my task 1 but yeah this is the overall task I don't know how you will save this maybe
this is a project which has multiple tasks under it
```
