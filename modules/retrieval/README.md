# retrieval

Finds the nodes and people in the user's tree that an input might be about. The model may only
name what retrieval offers, so a miss here cannot be repaired later.

| File | What it is |
| --- | --- |
| `interface.py` | The `Retriever` protocol: text, hints and the moment spoken in; candidates out |
| `hybrid.py` | The real retriever: vector and keyword search per level, merged, plus exact names, ancestors and the Inbox |
| `words.py` | Word windows for long inputs, and the keywords worth looking up |
| `fake.py` | The stand-in: offers every open node and every person. It never misses, so it says nothing about search quality |

How `hybrid.py` works, in order:

1. Embed any node without a vector for the current model (new, renamed, moved).
2. Embed the whole input, plus windows of 30 words every 15 words when it is longer.
3. For each level (domains; projects and streams; tasks and subtasks), search vectors and
   keywords, merge the two rankings by reciprocal rank fusion, keep the top 3, 5 and 8.
4. Add the nodes the rules module named exactly, every ancestor of a node kept, and the Inbox.
5. Offer the people named by name, alias, a distinctive word of either, or a rules hint.

Open nodes are offered, and done ones for 14 days after they were done. The limits are set in
`config.yaml`. Quality is measured by `make eval-retrieval`: the M1 target is that every ID an
expected answer uses is offered in 95% of the development cases.
