# retrieval

Finds the nodes and people in the user's tree that an input might be about. The model may only
name what retrieval offers, so a miss here cannot be repaired later.

| File | What it is |
| --- | --- |
| `interface.py` | The `Retriever` protocol |
| `fake.py` | The stand-in: offers every open node and every person. It never misses, so it says nothing about search quality |

The real hybrid search (vectors, keywords and aliases, top matches per level) is built in M1.
The Inbox must always be among the candidates.
