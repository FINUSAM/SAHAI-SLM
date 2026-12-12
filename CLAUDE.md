# Sahai Capture Engine: rules for the coding agent

This repo is a laptop prototype of the capture engine for Sahai, a GTD task app. It turns
dictated text into proposed GTD items and files them into the user's existing tree. The real
app is Flutter and runs on the phone; this repo exists to get the model, retrieval, prompt,
output format and test sets right first.

## Read these before writing code

1. `docs/SPEC.md` is the full design. It is the source of truth for scope, modules, data model,
   output contract, training plan, milestones and evaluation.
2. `docs/decision_rules.md` defines what a correct output is. Every label and test case follows it.
3. `docs/speech_style.md` describes how the owner speaks and what the recognizer gets wrong.
4. `contracts/proposal.schema.json` is the model's output format.
5. `data/dev/starter_cases.jsonl` holds worked examples against `data/seed_trees/demo_tree.json`.

If two of these disagree, stop and ask the owner. Do not pick one silently.

## How to work

- Work one milestone at a time, in the order in the spec (M0 to M5, then phase 2). At the end
  of each milestone, check its "Done when" line, report the result, and wait for the owner.
- Before each milestone, post a short plan: files you will add or change, and anything unclear.
- The spec has an "Open questions" list. Ask the owner about any that block the current
  milestone. Do not guess an answer and build on it.
- When something in the spec turns out to be wrong or impossible, say so and propose a change.
  Do not quietly do something different.
- Look up current documentation before using llama-cpp-python, sqlite-vec, FTS5, the embedding
  library, PEFT or Unsloth. Versions and APIs change; do not write them from memory.
- Check the licence of every model before downloading it. Sahai will be sold.

## Module rules (from the spec)

- The core pipeline takes text, never audio. Speech-to-text and the scheduler sit outside the core.
- Modules talk only through their interfaces and the shared types. No module imports another
  module's internals.
- `core/pipeline.py` is the only file that wires modules together. `config.yaml` picks each
  implementation, for example `placer: mock` or `placer: llamacpp`.
- Each module folder holds `interface.py`, its implementations, its own tests and a short README.
- Every module has a mock or fake implementation, so each one can be tested alone.
- Shared types are defined once as JSON Schema in `contracts/`. Python types are checked against
  them in tests.
- Keep files small and named for what they do. Prefer plain functions and dataclasses.

## Things that must always hold

- The model never writes a date or a repeat rule. The rules module resolves them; the model only
  attaches them. The validator removes any date the rules module did not produce.
- Nothing is saved without the user's approval. Suggested items start unticked.
- A new domain or a new person always needs confirmation.
- A stream has no due date and no outcome, and cannot be marked done. Only tasks and
  subtasks inside a stream repeat.
- Nothing is hard-deleted by the pipeline. "Drop" sets a status.
- No real user text goes to any cloud service. Cloud LLM calls are for synthetic data only.
- Golden cases never appear in training data, and the golden set is run only as a release gate.

## Ask the owner first

- Any change to the database schema or the output contract after M0.
- Any paid API call, and any download larger than about 2 GB.
- Adding a heavy dependency or a new service.
- Anything that sends data off the machine.

## Do not commit

- Model files (`models/`), real samples (`data/real_samples/`), `.env` files or API keys.

## Conventions

- Python 3.12, `pyproject.toml`, `pytest`, `ruff`. Type hints on public functions.
- Set up `make test`, `make run` and `make eval` in M0 and keep them working.
- Tests must pass before a milestone is reported as done. Report failures plainly.
- Time zone for all date logic comes from the request, never from the server clock alone.
