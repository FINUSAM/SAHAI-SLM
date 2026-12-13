"""A store that keeps everything in Python dicts. For tests and for runs that need no file.

It applies the same rules as the SQLite store, because both go through tree_ops.
"""

import math
import re
from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace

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

_WORD = re.compile(r"\w+")


class MemoryStore:
    def __init__(self, default_tz: str = "UTC", clock: Callable[[], str] = tree_ops.utc_now):
        self._tz = default_tz
        self._rows = _MemoryRows(clock)
        self._captures: dict[str, CaptureRecord] = {}
        tree_ops.ensure_inbox(self._rows)

    # --- the tree ---

    def tz(self) -> str:
        return self._tz

    def load_seed(self, seed: dict) -> None:
        problems = schema_errors("seed_tree", seed)
        if problems:
            raise TreeRuleError("seed tree does not match its schema: " + "; ".join(problems))
        tree_ops.require_empty(self._rows)
        self._tz = seed["tz"]
        self._rows.people = {p["id"]: from_dict(Person, p) for p in seed["people"]}
        self._rows.contexts = {c["name"]: from_dict(Context, c) for c in seed["contexts"]}
        tree_ops.load_seed_nodes(self._rows, seed["nodes"])

    def tree(self) -> list[Node]:
        return tree_ops.ordered(self._rows)

    def get_node(self, node_id: str) -> Node:
        return tree_ops.require(self._rows, node_id)

    def add_node(self, fields: dict, source: str = "manual") -> Node:
        return tree_ops.add(self._rows, fields, source)

    def update_node(self, node_id: str, changes: dict, source: str = "manual") -> Node:
        return tree_ops.update(self._rows, node_id, changes, source)

    def drop_node(self, node_id: str, source: str = "manual") -> Node:
        return tree_ops.drop(self._rows, node_id, source)

    def delete_node(self, node_id: str, source: str = "manual") -> None:
        tree_ops.delete(self._rows, node_id, source)

    def people(self) -> list[Person]:
        return list(self._rows.people.values())

    def contexts(self) -> list[Context]:
        return list(self._rows.contexts.values())

    def find_people(self, name: str) -> list[Person]:
        wanted = name.strip().lower()
        return [
            p for p in self.people()
            if wanted in [p.name.lower(), *(a.lower() for a in p.aliases)]
        ]  # fmt: skip

    def edits(self) -> list[dict]:
        return list(self._rows.edit_log)

    # --- search ---
    # Plain Python, with no index. Vector search gives the same order as the SQLite store.
    # Keyword search only counts matching words, so it ranks more roughly than FTS5's bm25.

    def nodes_without_vectors(self, version: str) -> list[Node]:
        return [
            n for n in self._rows.all()
            if n.type != "inbox" and n.status != "dropped"
            and self._rows.vectors.get(n.id, (None, None))[1] != version
        ]  # fmt: skip

    def put_vectors(self, vectors: dict[str, list[float]], version: str) -> None:
        for node_id, vec in vectors.items():
            self._rows.vectors[node_id] = (list(vec), version)

    def clear_vectors(self) -> None:
        self._rows.vectors.clear()

    def search_vector(
        self, vec: list[float], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        hits = []
        for node in self._searchable(types, done_since):
            stored = self._rows.vectors.get(node.id)
            if stored:
                hits.append(Hit(node=node, score=_cosine(vec, stored[0]), source="vector"))
        return sorted(hits, key=lambda h: -h.score)[:k]

    def search_keyword(
        self, words: list[str], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        wanted = {w.lower() for w in words}
        hits = []
        for node in self._searchable(types, done_since):
            text = " ".join([node.title, *node.aliases, node.notes or ""])
            found = len(wanted & set(_WORD.findall(text.lower())))
            if found:
                hits.append(Hit(node=node, score=float(found), source="keyword"))
        return sorted(hits, key=lambda h: -h.score)[:k]

    def _searchable(self, types: list[str], done_since: str) -> list[Node]:
        return [n for n in self._rows.all() if n.type in types and _findable(n, done_since)]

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
        kept = deepcopy(self._rows.__dict__)  # like a transaction: a broken rule saves nothing
        try:
            return save_ops.save(self._rows, items, list(new_people), capture_id, next_due or {})
        except Exception:
            self._rows.__dict__.update(kept)
            raise

    # --- the capture log ---

    def log_capture(self, record: CaptureRecord) -> None:
        problems = schema_errors("capture_record", to_dict(record))
        if problems:
            raise ValueError("capture record does not match its schema: " + "; ".join(problems))
        self._captures[record.id] = deepcopy(record)

    def get_capture(self, capture_id: str) -> CaptureRecord:
        if capture_id not in self._captures:
            raise NotFound(capture_id)
        return deepcopy(self._captures[capture_id])

    def captures(self, limit: int = 20) -> list[CaptureRecord]:
        newest = sorted(self._captures.values(), key=lambda r: r.created_at, reverse=True)
        return [deepcopy(r) for r in newest[:limit]]


class _MemoryRows:
    """The row primitives tree_ops needs, on plain dicts."""

    def __init__(self, clock: Callable[[], str]):
        self.now = clock
        self.nodes: dict[str, Node] = {}  # dicts keep insertion order
        self.people: dict[str, Person] = {}
        self.contexts: dict[str, Context] = {}
        self.edit_log: list[dict] = []
        self.next_numbers: dict[str, int] = {}
        self.vectors: dict[str, tuple[list[float], str]] = {}  # node ID: (vector, version)
        self.completions: list[tuple[str, str]] = []  # (node ID, when)

    def get(self, node_id: str) -> Node | None:
        node = self.nodes.get(node_id)
        return replace(node, aliases=list(node.aliases)) if node else None  # a copy, like SQL

    def children(self, node_id: str) -> list[Node]:
        return [self.get(n.id) for n in self.nodes.values() if n.parent_id == node_id]

    def all(self) -> list[Node]:
        return [self.get(node_id) for node_id in self.nodes]

    def insert(self, node: Node) -> None:
        self.nodes[node.id] = node

    def replace(self, node: Node) -> None:
        old = self.nodes.get(node.id)
        if old and old.path != node.path:
            self.vectors.pop(node.id, None)  # made from the old path; embedded again later
        self.nodes[node.id] = node

    def remove(self, node_id: str) -> None:
        del self.nodes[node_id]
        self.vectors.pop(node_id, None)

    def has_person(self, person_id: str) -> bool:
        return person_id in self.people

    def has_context(self, name: str) -> bool:
        return name in self.contexts

    def next_id(self, node_type: str) -> str:
        prefix = tree_ops.ID_PREFIX[node_type]
        number = max(
            self.next_numbers.get(prefix, 0), tree_ops.first_free_number(prefix, list(self.nodes))
        )
        self.next_numbers[prefix] = number + 1
        return f"{prefix}{number}"

    def add_person(self, name: str) -> str:
        number = max(self.next_numbers.get("PE", 0),
                     tree_ops.first_free_number("PE", list(self.people)))  # fmt: skip
        self.next_numbers["PE"] = number + 1
        self.people[f"PE{number}"] = Person(id=f"PE{number}", name=name)
        return f"PE{number}"

    def add_completion(self, node_id: str, completed_at: str) -> None:
        self.completions.append((node_id, completed_at))

    def log_edit(
        self, node_id: str, action: str, source: str, before: Node | None, after: Node | None,
        capture_id: str | None = None,
    ) -> None:  # fmt: skip
        self.edit_log.append(
            {
                "node_id": node_id,
                "capture_id": capture_id,
                "action": action,
                "source": source,
                "before": to_dict(before) if before else None,
                "after": to_dict(after) if after else None,
                "created_at": self.now(),
            }
        )


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def _findable(node: Node, done_since: str) -> bool:
    """Open, or done at or after `done_since`. Never the Inbox."""
    if node.type == "inbox":
        return False
    return node.status == "open" or (
        node.status == "done" and (node.completed_at or "") >= done_since
    )
