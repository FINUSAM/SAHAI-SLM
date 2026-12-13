# store

Holds the user's GTD tree, the people, the contexts and the logs. One SQLite file in the real
store.

| File | What it is |
| --- | --- |
| `interface.py` | The `Store` protocol and `NotFound`. The only thing other modules import |
| `schema.sql` | The database schema. Changing it after M0 needs the owner's approval |
| `tree_ops.py` | Add, update, drop, delete and seed loading, written once for every store. All checks run before anything is written |
| `save_ops.py` | Saving a reviewed proposal: each action (create, move, done, reschedule, hand over, note) as tree_ops calls, logged with the capture's ID. The store runs it as one transaction |
| `sqlite_store.py` | The real store: SQLite, FTS5 keyword index, sqlite-vec vector table |
| `memory_store.py` | The stand-in: the same behaviour on Python dicts, for tests and evaluation |

Both stores pass the same tests in `tests/test_store_contract.py`, because both hand the work to
`tree_ops.py` and only supply reading and writing of rows.

The structure rules themselves (what may sit under what) are in `core/tree_rules.py`, shared
with the validator.

Built: the tree, manual edits, the edit log, people, contexts, and search (M1). The keyword
index is kept in step with every write. A rename or move clears the stored vectors of the node
and everything under it; retrieval embeds them again. Search returns open nodes and nodes done
since a given time, never dropped ones or the Inbox. Saving a reviewed proposal and the capture
log (M3). Not built yet: finding similar past captures for the prompt (M4); that method raises
`NotImplementedError` naming the milestone.

The in-memory store searches with plain Python: vector order is the same as SQLite's, keyword
ranking only counts matching words.

Porting note: `tree_ops.py` and `core/tree_rules.py` are the logic to port. A Dart store only
needs the eleven row primitives listed in the `Rows` protocol at the top of `tree_ops.py`.
