# store

Holds the user's GTD tree, the people, the contexts and the logs. One SQLite file in the real
store.

| File | What it is |
| --- | --- |
| `interface.py` | The `Store` protocol and `NotFound`. The only thing other modules import |
| `schema.sql` | The database schema. Changing it after M0 needs the owner's approval |
| `tree_ops.py` | Add, update, drop, delete and seed loading, written once for every store. All checks run before anything is written |
| `sqlite_store.py` | The real store: SQLite, FTS5 keyword index, sqlite-vec vector table |
| `memory_store.py` | The stand-in: the same behaviour on Python dicts, for tests and evaluation |

Both stores pass the same tests in `tests/test_store_contract.py`, because both hand the work to
`tree_ops.py` and only supply reading and writing of rows.

The structure rules themselves (what may sit under what) are in `core/tree_rules.py`, shared
with the validator.

Built in M0: the tree, manual edits, the edit log, people, contexts, and the keyword index kept
in step with the tree. Not built yet: search (M1), saving a reviewed proposal and the capture
log (M3). Those methods raise `NotImplementedError` naming the milestone.

Porting note: `tree_ops.py` and `core/tree_rules.py` are the logic to port. A Dart store only
needs the eleven row primitives listed in the `Rows` protocol at the top of `tree_ops.py`.
