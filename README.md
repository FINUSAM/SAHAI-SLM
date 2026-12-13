# Sahai Capture Engine: prototype

A laptop test bench for the capture engine of Sahai, a GTD task app. It turns dictated text into
proposed GTD items and files them into the user's existing tree. The design is in
`docs/SPEC.md`.

**State: M3 (review loop) is built.** Type or dictate a message, review the proposal, answer
its questions, fix and tick items, save, and see the correction in the capture log, all on one
page. M2's untuned models are the engine for now; their accuracy is in `docs/m2_results.md`.
`config.yaml` keeps the placer on `mock`, so `make run` needs no language model; set
`placer: use: llamacpp` and download a model (`make llm`) to try a real one.

**M4 (fine-tuning) is under way.** The training cases, the fine-tune script and the AWS runner
are ready; the first training run is next. See `docs/m4_training.md`.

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
| `make train-cases` | M4: expands the written training cases in `data/train/src/` and checks them |
| `make train-examples` | M4: turns the training cases into chat examples with real retrieval |
| `make eval-tuned LLM=... TUNED=...` | M4: the development cases with a fine-tuned GGUF, into `results/m4/` |
| `make coverage` | Rewrites `docs/coverage.md` |
| `make review` | Rewrites `docs/case_review.md` |

With `make run` going, open `http://127.0.0.1:8000/` for the capture page. The mic works only
where the browser can recognise speech on the device itself (recent Chrome or Edge with an
English speech pack); otherwise type. Nothing is sent to a cloud service.

`http://127.0.0.1:8000/docs` lists the routes: `/capture`, `/capture/{id}/answer` and
`/capture/{id}/commit` for the review loop, `/captures` for the capture log, `/scheduled` for
the notifications still to come, `/tree` and `/nodes` for manual edits, and `/reindex` to embed
the whole tree again.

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
| `apps/web/` | The capture and review page, served at `/` |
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
