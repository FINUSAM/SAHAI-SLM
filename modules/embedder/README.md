# embedder

Turns texts into vectors of 384 numbers, for vector search over the tree and over past captures.

| File | What it is |
| --- | --- |
| `interface.py` | The `Embedder` protocol and `DIMENSIONS` |
| `fake.py` | The stand-in: a repeatable vector made from a hash of the text. It carries no meaning |

The real multilingual embedding model is added in M1. `DIMENSIONS` must match the `node_vec`
table in `modules/store/schema.sql`.
