# embedder

Turns texts into vectors of 384 numbers, for vector search over the tree.

| File | What it is |
| --- | --- |
| `interface.py` | The `Embedder` protocol, `DIMENSIONS` and the two roles: `document` (a stored path) and `query` (what the user said) |
| `onnx.py` | The real embedder: tokenizer, ONNX Runtime, pooling, unit length. The phone runs the same model file the same way |
| `known_models.py` | The models it can run, each pinned to one revision, with its licence, pooling and prefixes |
| `download.py` | Fetches a model's two files into `models/embed/<name>/` (git-ignored). `make models` |
| `fake.py` | The stand-in: a repeatable vector made from a hash of the text. It carries no meaning |

The model in use is `multilingual-e5-small` (MIT). It was chosen in M1 from three candidates by
`make eval-retrieval ARGS=--all-models`; see `docs/CHANGES.md`.

Each vector is stored with the embedder's `version` (model name and revision). Changing the
model makes every stored vector out of date, and retrieval embeds the tree again on its next run.
`DIMENSIONS` must match the `node_vec` table in `modules/store/schema.sql`.

Porting note: the steps in `onnx.py` are the whole recipe. Add the prefix, tokenize, run the
model, pool (mean over real tokens, or the first token), divide by the length.
