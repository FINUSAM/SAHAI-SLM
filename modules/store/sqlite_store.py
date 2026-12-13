"""The real store: one SQLite file with FTS5 for keyword search and sqlite-vec for vectors.

It holds the tree, the people, the contexts, the edit log, the capture log and the two search
indexes.
"""

import json
import sqlite3
from array import array
from collections.abc import Callable
from dataclasses import fields
from pathlib import Path

import sqlite_vec

from core.contracts import schema_errors
from core.tree_rules import TreeRuleError
from core.types import (
    CaptureRecord,
    Context,
    Hit,
    Item,
    NewPerson,
    Node,
    Person,
    from_dict,
    to_dict,
)
from modules.store import save_ops, tree_ops
from modules.store.interface import NotFound

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = "1"
NODE_COLUMNS = tuple(f.name for f in fields(Node))
CAPTURE_COLUMNS = tuple(f.name for f in fields(CaptureRecord))


class SqliteStore:
    def __init__(
        self, path: str, default_tz: str = "UTC", clock: Callable[[], str] = tree_ops.utc_now
    ):
        """Open the database at `path` (":memory:" for a throwaway one), creating it if new."""
        # One connection is shared with the API's worker thread; the API serializes its calls.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self.db.execute("pragma foreign_keys = on")
        self._rows = _SqliteRows(self.db, clock)
        if not self.db.execute("select 1 from sqlite_master where name = 'meta'").fetchone():
            self.db.executescript(SCHEMA_PATH.read_text())
            with self.db:
                self._rows.set_meta("schema_version", SCHEMA_VERSION)
                self._rows.set_meta("tz", default_tz)
        with self.db:
            tree_ops.ensure_inbox(self._rows)

    # --- the tree ---

    def tz(self) -> str:
        return self._rows.get_meta("tz")

    def load_seed(self, seed: dict) -> None:
        problems = schema_errors("seed_tree", seed)
        if problems:
            raise TreeRuleError("seed tree does not match its schema: " + "; ".join(problems))
        tree_ops.require_empty(self._rows)
        with self.db:
            self._rows.set_meta("tz", seed["tz"])
            for person in seed["people"]:
                self.db.execute(
                    "insert into people (id, name, aliases, domain_id) values (?, ?, ?, ?)",
                    (person["id"], person["name"], json.dumps(person.get("aliases", [])),
                     person.get("domain_id")),
                )  # fmt: skip
            for context in seed["contexts"]:
                self.db.execute(
                    "insert into contexts (name, aliases) values (?, ?)",
                    (context["name"], json.dumps(context.get("aliases", []))),
                )
            tree_ops.load_seed_nodes(self._rows, seed["nodes"])

    def tree(self) -> list[Node]:
        return tree_ops.ordered(self._rows)

    def get_node(self, node_id: str) -> Node:
        return tree_ops.require(self._rows, node_id)

    def add_node(self, fields: dict, source: str = "manual") -> Node:
        with self.db:
            return tree_ops.add(self._rows, fields, source)

    def update_node(self, node_id: str, changes: dict, source: str = "manual") -> Node:
        with self.db:
            return tree_ops.update(self._rows, node_id, changes, source)

    def drop_node(self, node_id: str, source: str = "manual") -> Node:
        with self.db:
            return tree_ops.drop(self._rows, node_id, source)

    def delete_node(self, node_id: str, source: str = "manual") -> None:
        with self.db:
            tree_ops.delete(self._rows, node_id, source)

    def people(self) -> list[Person]:
        rows = self.db.execute("select * from people order by rowid").fetchall()
        return [
            Person(id=r["id"], name=r["name"], aliases=json.loads(r["aliases"]),
                   domain_id=r["domain_id"])
            for r in rows
        ]  # fmt: skip

    def contexts(self) -> list[Context]:
        rows = self.db.execute("select * from contexts order by rowid").fetchall()
        return [Context(name=r["name"], aliases=json.loads(r["aliases"])) for r in rows]

    def find_people(self, name: str) -> list[Person]:
        wanted = name.strip().lower()
        return [
            p for p in self.people()
            if wanted in [p.name.lower(), *(a.lower() for a in p.aliases)]
        ]  # fmt: skip

    def edits(self) -> list[dict]:
        rows = self.db.execute("select * from edit_log order by id").fetchall()
        return [
            {
                "node_id": r["node_id"],
                "capture_id": r["capture_id"],
                "action": r["action"],
                "source": r["source"],
                "before": json.loads(r["before"]) if r["before"] else None,
                "after": json.loads(r["after"]) if r["after"] else None,
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    # --- search ---

    def nodes_without_vectors(self, version: str) -> list[Node]:
        rows = self.db.execute(
            "select n.* from nodes n left join node_vec v on v.node_id = n.id "
            "where n.type != 'inbox' and n.status != 'dropped' "
            "and (v.node_id is null or v.embedding_model_version != ?) order by n.rowid",
            (version,),
        ).fetchall()
        return [_node(r) for r in rows]

    def put_vectors(self, vectors: dict[str, list[float]], version: str) -> None:
        with self.db:
            for node_id, vec in vectors.items():
                # vec0 tables have no "insert or replace", so the old row goes first.
                self.db.execute("delete from node_vec where node_id = ?", (node_id,))
                self.db.execute(
                    "insert into node_vec (node_id, embedding, embedding_model_version) "
                    "values (?, ?, ?)",
                    (node_id, sqlite_vec.serialize_float32(vec), version),
                )

    def clear_vectors(self) -> None:
        with self.db:
            self.db.execute("delete from node_vec")

    def search_vector(
        self, vec: list[float], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        # vec0 picks the nearest rows before any join, so it is asked for every row and the
        # filter is applied after. Float vectors are compared one by one anyway, so this
        # costs no more than asking for k.
        everything = self.db.execute("select count(*) from node_vec").fetchone()[0]
        if not everything or not types:
            return []
        marks = ", ".join("?" for _ in types)
        rows = self.db.execute(
            "with near as (select node_id, distance from node_vec "
            "              where embedding match ? and k = ?) "
            "select n.*, near.distance from near join nodes n on n.id = near.node_id "
            f"where n.type in ({marks}) and {_SEARCHABLE} order by near.distance limit ?",
            (sqlite_vec.serialize_float32(vec), everything, *types, done_since, k),
        ).fetchall()
        return [_hit(r, 1.0 - r["distance"], "vector") for r in rows]

    def search_keyword(
        self, words: list[str], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        if not words or not types:
            return []
        # Each word is quoted, so nothing in it is read as FTS5 query syntax.
        quoted = " OR ".join('"' + w.replace('"', '""') + '"' for w in words)
        query = "{title aliases notes} : (" + quoted + ")"
        marks = ", ".join("?" for _ in types)
        rows = self.db.execute(
            "select n.*, bm25(node_fts) as rank from node_fts join nodes n "
            "on n.id = node_fts.node_id where node_fts match ? "
            f"and n.type in ({marks}) and {_SEARCHABLE} order by rank limit ?",
            (query, *types, done_since, k),
        ).fetchall()
        return [_hit(r, -r["rank"], "keyword") for r in rows]  # bm25: lower is better

    def similar_captures(self, vec: list[float], k: int) -> list[CaptureRecord]:
        raise NotImplementedError("past corrections go into the prompt from M4")

    # --- saving a reviewed proposal (M3) ---

    def save(
        self,
        items: list[Item],
        new_people: list[NewPerson] = (),
        capture_id: str | None = None,
        next_due: dict[str, str] | None = None,
    ) -> dict[str, str]:
        with self.db:  # one transaction: a broken rule saves nothing
            return save_ops.save(self._rows, items, list(new_people), capture_id, next_due or {})

    # --- the capture log ---

    def log_capture(self, record: CaptureRecord) -> None:
        """Write the record, or replace the one with the same ID (a later round of it)."""
        problems = schema_errors("capture_record", to_dict(record))
        if problems:
            raise ValueError("capture record does not match its schema: " + "; ".join(problems))
        data = to_dict(record)
        values = {c: data.get(c) for c in CAPTURE_COLUMNS}
        for column in ("rules_hints", "candidates", "examples_used", "model_output", "answers",
                       "final_output"):  # fmt: skip
            values[column] = None if values[column] is None else json.dumps(values[column])
        values["examples_used"] = values["examples_used"] or "[]"
        values["embedding"] = _blob(record.embedding)
        marks = ", ".join("?" for _ in CAPTURE_COLUMNS)
        with self.db:
            self.db.execute(
                f"insert or replace into capture_log ({', '.join(CAPTURE_COLUMNS)}) "
                f"values ({marks})",
                tuple(values[c] for c in CAPTURE_COLUMNS),
            )

    def get_capture(self, capture_id: str) -> CaptureRecord:
        row = self.db.execute("select * from capture_log where id = ?", (capture_id,)).fetchone()
        if row is None:
            raise NotFound(capture_id)
        return _capture(row)

    def captures(self, limit: int = 20) -> list[CaptureRecord]:
        rows = self.db.execute(
            "select * from capture_log order by created_at desc, rowid desc limit ?", (limit,)
        ).fetchall()
        return [_capture(r) for r in rows]


class _SqliteRows:
    """The row primitives tree_ops needs, written as SQL. Keeps node_fts in step with nodes."""

    def __init__(self, db: sqlite3.Connection, clock: Callable[[], str]):
        self.db = db
        self.now = clock

    def get(self, node_id: str) -> Node | None:
        row = self.db.execute("select * from nodes where id = ?", (node_id,)).fetchone()
        return _node(row) if row else None

    def children(self, node_id: str) -> list[Node]:
        rows = self.db.execute(
            "select * from nodes where parent_id = ? order by rowid", (node_id,)
        ).fetchall()
        return [_node(r) for r in rows]

    def all(self) -> list[Node]:
        return [_node(r) for r in self.db.execute("select * from nodes order by rowid")]

    def insert(self, node: Node) -> None:
        marks = ", ".join("?" for _ in NODE_COLUMNS)
        self.db.execute(
            f"insert into nodes ({', '.join(NODE_COLUMNS)}) values ({marks})", _values(node)
        )
        self._index(node)

    def replace(self, node: Node) -> None:
        old = self.get(node.id)
        sets = ", ".join(f"{c} = ?" for c in NODE_COLUMNS)
        self.db.execute(f"update nodes set {sets} where id = ?", (*_values(node), node.id))
        self.db.execute("delete from node_fts where node_id = ?", (node.id,))
        self._index(node)
        if old and old.path != node.path:
            # The stored vector was made from the old path. Retrieval embeds the node again.
            self.db.execute("delete from node_vec where node_id = ?", (node.id,))

    def remove(self, node_id: str) -> None:
        self.db.execute("delete from node_fts where node_id = ?", (node_id,))
        self.db.execute("delete from node_vec where node_id = ?", (node_id,))
        self.db.execute("delete from nodes where id = ?", (node_id,))

    def has_person(self, person_id: str) -> bool:
        found = self.db.execute("select 1 from people where id = ?", (person_id,)).fetchone()
        return found is not None

    def has_context(self, name: str) -> bool:
        found = self.db.execute("select 1 from contexts where name = ?", (name,)).fetchone()
        return found is not None

    def next_id(self, node_type: str) -> str:
        prefix = tree_ops.ID_PREFIX[node_type]
        key = f"next_id:{prefix}"
        ids = [r["id"] for r in self.db.execute("select id from nodes")]
        number = max(int(self.get_meta(key) or 0), tree_ops.first_free_number(prefix, ids))
        self.set_meta(key, str(number + 1))  # a deleted node's ID is never handed out again
        return f"{prefix}{number}"

    def log_edit(
        self, node_id: str, action: str, source: str, before: Node | None, after: Node | None,
        capture_id: str | None = None,
    ) -> None:  # fmt: skip
        self.db.execute(
            "insert into edit_log (capture_id, node_id, action, source, before, after, created_at)"
            " values (?, ?, ?, ?, ?, ?, ?)",
            (capture_id, node_id, action, source, _json_or_none(before), _json_or_none(after),
             self.now()),
        )  # fmt: skip

    def add_person(self, name: str) -> str:
        ids = [r["id"] for r in self.db.execute("select id from people")]
        number = max(int(self.get_meta("next_id:PE") or 0), tree_ops.first_free_number("PE", ids))
        self.set_meta("next_id:PE", str(number + 1))
        self.db.execute("insert into people (id, name) values (?, ?)", (f"PE{number}", name))
        return f"PE{number}"

    def add_completion(self, node_id: str, completed_at: str) -> None:
        self.db.execute(
            "insert into completions (node_id, completed_at) values (?, ?)",
            (node_id, completed_at),
        )

    def get_meta(self, key: str) -> str | None:
        row = self.db.execute("select value from meta where key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        self.db.execute(
            "insert into meta (key, value) values (?, ?) "
            "on conflict (key) do update set value = excluded.value",
            (key, value),
        )

    def _index(self, node: Node) -> None:
        self.db.execute(
            "insert into node_fts (node_id, title, aliases, path, notes) values (?, ?, ?, ?, ?)",
            (node.id, node.title, " ".join(node.aliases), node.path, node.notes or ""),
        )


# Open, or done recently. The ? is the done_since time.
_SEARCHABLE = "(n.status = 'open' or (n.status = 'done' and n.completed_at >= ?))"


def _hit(row: sqlite3.Row, score: float, source: str) -> Hit:
    return Hit(node=_node(row), score=score, source=source)


def _node(row: sqlite3.Row) -> Node:
    values = {k: row[k] for k in NODE_COLUMNS}
    values["aliases"] = json.loads(values["aliases"])
    return Node(**values)


def _values(node: Node) -> tuple:
    return tuple(
        json.dumps(node.aliases) if column == "aliases" else getattr(node, column)
        for column in NODE_COLUMNS
    )


def _json_or_none(node: Node | None) -> str | None:
    return json.dumps(to_dict(node)) if node else None


def _capture(row: sqlite3.Row) -> CaptureRecord:
    data = {c: row[c] for c in CAPTURE_COLUMNS}
    for column in ("rules_hints", "candidates", "examples_used", "model_output", "answers",
                   "final_output"):  # fmt: skip
        data[column] = json.loads(data[column]) if data[column] is not None else None
    data["embedding"] = _floats(row["embedding"])
    return from_dict(CaptureRecord, {k: v for k, v in data.items() if v is not None})


def _blob(vec: list[float] | None) -> bytes | None:
    return None if vec is None else sqlite_vec.serialize_float32(vec)


def _floats(blob: bytes | None) -> list[float] | None:
    return None if blob is None else list(array("f", blob))
