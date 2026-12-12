"""`make setup` runs this to confirm the machine can run the store.

The store needs three things from Python's SQLite: loading extensions (for sqlite-vec), the
FTS5 keyword index, and sqlite-vec itself. Some Python builds, notably the one that ships with
macOS, cannot load extensions. The Python that uv installs can.
"""

import sqlite3
import sys


def problems() -> list[str]:
    found = []
    db = sqlite3.connect(":memory:")
    if not hasattr(db, "enable_load_extension"):
        return ["this Python's sqlite3 cannot load extensions; use the Python that uv installs"]
    try:
        import sqlite_vec

        db.enable_load_extension(True)
        sqlite_vec.load(db)
        db.execute("create virtual table v using vec0 (id text primary key, e float[4])")
    except Exception as error:  # report whatever went wrong, in plain words
        found.append(f"sqlite-vec did not load: {error}")
    try:
        db.execute("create virtual table f using fts5 (t)")
    except sqlite3.OperationalError as error:
        found.append(f"FTS5 is not available: {error}")
    return found


if __name__ == "__main__":
    issues = problems()
    for issue in issues:
        print("PROBLEM:", issue)
    if not issues:
        print(f"OK: Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}, "
              "sqlite-vec and FTS5 work")  # fmt: skip
    sys.exit(1 if issues else 0)
