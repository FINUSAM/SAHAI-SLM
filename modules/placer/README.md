# placer

Decides what the input means and where each item goes. In the real engine this is the small
language model, run by llama.cpp with a grammar that forces valid output.

| File | What it is |
| --- | --- |
| `interface.py` | The `Placer` protocol |
| `mock.py` | The stand-in: returns the written answer for a text it knows, and files any other text as one Inbox item |

The model-backed placer, its prompt and its grammar builder are built in M2. The output format
is `contracts/proposal.schema.json`.
