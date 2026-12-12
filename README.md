# Sahai Capture Engine: prototype

A laptop test bench for the capture engine of Sahai, a GTD task app. It turns dictated text into
proposed GTD items and files them into the user's existing tree. The design is in
`docs/SPEC.md`.

**State: M2 (baseline model) is built.** The tree store, the API for manual edits, retrieval,
the rules module, the validator and a llama.cpp placer with three untuned models work, and the
evaluation harness scores them (`docs/m2_results.md`). There is no capture screen yet (M3).
`config.yaml` keeps the placer on `mock`, so `make run` needs no language model.

## Set up and run

Needs [uv](https://docs.astral.sh/uv/). uv installs its own Python 3.12, because the Python
that ships with macOS cannot load the sqlite-vec extension.

| Command | Does |
| --- | --- |
| `make setup` | Creates the environment and checks that SQLite can load sqlite-vec and FTS5 |
| `make models` | Downloads the embedding model (about 470 MB) into `models/embed/`, which git ignores. Needed by `make run` |
| `make test` | Lint, the case checker, then the tests |
| `make run` | Starts the API on `http://127.0.0.1:8000`. A new database gets the seed tree named in `config.yaml` |
| `make eval` | Runs the development cases through the pipeline and prints scores by case type |
| `make eval-retrieval` | The M1 check: whether every ID each expected answer needs is among the candidates. `ARGS=--all-models` compares the three models |
| `make llm LLM=granite-4.2-3b` | Downloads a language model (1.3–2.3 GB) into `models/llm/`. `LLM=--all` for all three |
| `make eval-model LLM=granite-4.2-3b PASSES=1` | The development cases with a real model, into `results/m2/`. 45–100 minutes on 4 cores; resumes if stopped |
| `make m2-report` | Score and speed tables for every run in `results/m2/` |
| `make bench-sizes`, `make bench-report` | The phone benchmark's token counts, and its result table (see `bench/phone/README.md`) |
| `make coverage` | Rewrites `docs/coverage.md` |
| `make review` | Rewrites `docs/case_review.md` |

With the API running, `http://127.0.0.1:8000/docs` lists the routes: `/health`, `/tree`, and
`/nodes` to add, change, drop and delete nodes by hand, and `/reindex` to embed the whole tree
again.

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
| `eval/` | Case checker, scorer, evaluation runner, coverage and review-sheet writers, M2 reports |
| `results/m2/` | The baseline runs: every case's proposal, flags, checks and timing |
| `bench/phone/` | The phone benchmark kit |
| `data/seed_trees/` | Four invented GTD trees: demo, empty, shop owner, and busy (184 nodes, for retrieval) |
| `data/dev/` | 132 development cases over the 32 case types |
| `models/` | Downloaded model files. Never committed |

## What the owner must supply later

- Now (M2): a mid-range Android phone for the speed benchmark, run with `bench/phone/`.
- From M4: an API key for the cloud LLM that writes synthetic data, and a GPU for fine-tuning.
- Exports of existing dictated planning chats, for `data/real_samples/`.
- A copy of the owner's real GTD structure, when ready to share it.
