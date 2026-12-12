# Sahai Capture Engine: starter kit

Documents and data for starting the prototype with a coding agent. There is no code yet; the
agent writes it, one milestone at a time.

## How to start

1. Put this folder in a new git repository.
2. Open the coding agent with this folder as its working directory.
3. Paste the text from `PROMPT.md` (everything below the line).
4. Answer its questions, approve its M0 plan, and let it build M0.

## What is here

| File | What it is |
| --- | --- |
| `PROMPT.md` | The first message to give the coding agent |
| `CLAUDE.md` | Standing rules the agent follows in every session |
| `docs/SPEC.md` | The full design, exported from the living doc |
| `docs/decision_rules.md` | What counts as a correct output (v0 draft, needs the owner's review) |
| `docs/speech_style.md` | How the owner speaks and what the recognizer gets wrong |
| `docs/CHANGES.md` | Edits made in this repo after the export, to carry back into the living doc |
| `contracts/proposal.schema.json` | The model's output format as JSON Schema |
| `data/seed_trees/demo_tree.json` | A sample GTD tree |
| `data/dev/starter_cases.jsonl` | 20 worked examples covering 20 of the 24 case types, against the sample tree |

## What the owner must supply later

- Answers to the open questions in `docs/SPEC.md`.
- From M2: a mid-range Android phone for the speed benchmark.
- From M4: an API key for the cloud LLM that writes synthetic data, and a GPU for fine-tuning.
- Exports of existing dictated planning chats, for `data/real_samples/`.
