# Sahai Capture Engine prototype. Needs uv (https://docs.astral.sh/uv/).
.PHONY: setup models llm test lint check-cases coverage review run eval eval-retrieval \
	eval-model bench-sizes bench-report m2-report train-cases train-examples

PY := uv run --quiet python

setup:            ## create the Python 3.12 environment and check SQLite can load sqlite-vec
	uv sync
	$(PY) -m core.selfcheck

MODEL ?= multilingual-e5-small

models:           ## download the embedding model (about 470 MB) into models/embed; MODEL=... or --all
	$(PY) -m modules.embedder.download $(MODEL)

LLM ?= qwen3-1.7b
PASSES ?= 1

llm:              ## download a language model (1.3-2.3 GB) into models/llm; LLM=... or LLM=--all
	$(PY) -m modules.placer.download $(LLM)

test: lint check-cases   ## lint, check the cases, run the tests
	uv run --quiet pytest

lint:
	uv run --quiet ruff check .

check-cases:      ## every dev and training case against the schema, its tree and the decision rules
	$(PY) -m eval.check_cases data/dev
	$(PY) -m eval.check_cases data/train/cases

coverage:         ## rewrite docs/coverage.md: case type -> decision rules -> cases
	$(PY) -m eval.coverage --write

review:           ## rewrite docs/case_review.md: the cases in a form the owner can read
	$(PY) -m eval.review_sheet data/dev

run:              ## start the API on http://127.0.0.1:8000 (loads the seed tree into a new database)
	uv run --quiet uvicorn apps.api.main:create_app --factory --host 127.0.0.1 --port 8000

eval:             ## run the dev cases through the pipeline and print scores by case type
	$(PY) -m eval.run_eval data/dev

eval-retrieval:   ## M1 check: is every ID each answer needs among the candidates? ARGS=--all-models
	$(PY) -m eval.retrieval_eval data/dev --misses $(ARGS)

eval-model:       ## M2: the dev cases with a real model; LLM=... PASSES=1 FORMAT=json|compact (30-90 min)
	mkdir -p results/m2
	$(PY) -m eval.run_eval data/dev --placer llamacpp --model $(LLM) --passes $(or $(PASSES),1) \
		--format $(or $(FORMAT),json) \
		--json results/m2/$(LLM)_$(or $(PASSES),1)pass$(if $(filter compact,$(FORMAT)),_compact).json

bench-sizes:      ## M2: write bench/phone/sizes.env from the eval-model results
	$(PY) -m eval.bench_sizes results/m2/*_1pass.json

bench-report:     ## M2: the phone speed table from the files run_bench.sh wrote (DIR=bench/phone/results)
	$(PY) -m eval.bench_report $(or $(DIR),bench/phone/results)

m2-report:        ## M2: score tables by case type, by check and speed, for every run in results/m2
	$(PY) -m eval.m2_report results/m2/*.json

train-cases:      ## M4: expand the written training cases (data/train/src/*.yaml) into data/train/cases
	$(PY) -m training.tree_outline data/train/trees data/seed_trees
	$(PY) -m training.author data/train/src data/train/cases

train-examples:   ## M4: training cases -> chat examples with real retrieval (needs make models)
	$(PY) -m training.build_examples data/train/cases data/train/examples.jsonl

eval-tuned:       ## M4: the dev cases with a fine-tuned model; LLM=<base> TUNED=models/llm/tuned/<run>.gguf
	mkdir -p results/m4
	$(PY) -m eval.run_eval data/dev --model $(LLM) --tuned $(TUNED) \
		--json results/m4/$(notdir $(basename $(TUNED))).json
