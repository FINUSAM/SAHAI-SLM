# Sahai Capture Engine: prototype

A laptop test bench for the capture engine of Sahai, a GTD task app. It turns dictated text into
proposed GTD items and files them into the user's existing tree. The design is in
`docs/SPEC.md`.

**State: M0 (skeleton) is built.** The tree store, the API for manual edits, the shared types,
the stand-in modules and the evaluation harness work. There is no language model, no real
search and no capture screen yet; those are M1 to M3.

## Set up and run

Needs [uv](https://docs.astral.sh/uv/). uv installs its own Python 3.12, because the Python
that ships with macOS cannot load the sqlite-vec extension.

| Command | Does |
| --- | --- |
| `make setup` | Creates the environment and checks that SQLite can load sqlite-vec and FTS5 |
| `make test` | Lint, the case checker, then the tests |
| `make run` | Starts the API on `http://127.0.0.1:8000`. A new database gets the seed tree named in `config.yaml` |
| `make eval` | Runs the development cases through the pipeline and prints scores by case type |
| `make coverage` | Rewrites `docs/coverage.md` |
| `make review` | Rewrites `docs/case_review.md` |

With the API running, `http://127.0.0.1:8000/docs` lists the routes: `/health`, `/tree`, and
`/nodes` to add, change, drop and delete nodes by hand.

`make eval` with `placer: mock` only proves the harness works. The mock replays the written
answers, so every case passes. It says nothing about model quality.

## What is here

| Path | What it is |
| --- | --- |
| `CLAUDE.md` | Standing rules for the coding agent |
| `PROMPT.md` | The first message that was given to the coding agent |
| `docs/SPEC.md` | The full design, exported from the living doc and edited since (see `docs/CHANGES.md`) |
| `docs/decision_rules.md` | What counts as a correct output |
| `docs/speech_style.md` | How the owner speaks and what the recognizer gets wrong |
| `docs/CHANGES.md` | Every edit made in this repo after the export, to carry back into the living doc |
| `docs/coverage.md` | Case type → decision rules → cases. Generated, and checked by a test |
| `docs/case_review.md` | The development cases in readable form, judgement calls first. Generated |
| `contracts/` | The shared types as JSON Schema. `proposal.schema.json` is the model's output format |
| `config.yaml` | Picks the implementation of each module |
| `core/` | Shared types, structure rules, config, and `pipeline.py`, the only file that wires modules together |
| `modules/` | One folder per module: `interface.py`, implementations, tests, README |
| `apps/api/` | The HTTP API |
| `eval/` | Case checker, scorer, evaluation runner, coverage and review-sheet writers |
| `data/seed_trees/` | Three invented GTD trees: demo, empty, shop owner |
| `data/dev/` | 51 development cases over the 32 case types |

## What the owner must supply later

- From M2: a mid-range Android phone for the speed benchmark.
- From M4: an API key for the cloud LLM that writes synthetic data, and a GPU for fine-tuning.
- Exports of existing dictated planning chats, for `data/real_samples/`.
- A copy of the owner's real GTD structure, when ready to share it.
