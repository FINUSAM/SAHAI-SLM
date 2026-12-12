"""A store that keeps everything in Python dicts. For tests and for runs that need no file.

It applies the same rules as the SQLite store, because both go through tree_ops.
"""

from collections.abc import Callable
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
from modules.store import tree_ops


class MemoryStore:
    def __init__(self, default_tz: str = "UTC", clock: Callable[[], str] = tree_ops.utc_now):
        self._tz = default_tz
        self._rows = _MemoryRows(clock)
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

    # --- search (M1) ---

    def search_vector(self, vec: list[float], k: int, types: list[str]) -> list[Hit]:
        raise NotImplementedError("vector search is built in M1")

    def search_keyword(self, query: str, k: int, types: list[str]) -> list[Hit]:
        raise NotImplementedError("keyword search is built in M1")

    def similar_captures(self, vec: list[float], k: int) -> list[CaptureRecord]:
        raise NotImplementedError("searching past captures is built in M3")

    # --- saving a reviewed proposal (M3) ---

    def save(self, items: list[Item], new_people: list[NewPerson] = ()) -> list[str]:
        raise NotImplementedError("saving a reviewed proposal is built in M3")

    def log_capture(self, record: CaptureRecord) -> None:
        raise NotImplementedError("the capture log is written from M3")


class _MemoryRows:
    """The row primitives tree_ops needs, on plain dicts."""

    def __init__(self, clock: Callable[[], str]):
        self.now = clock
        self.nodes: dict[str, Node] = {}  # dicts keep insertion order
        self.people: dict[str, Person] = {}
        self.contexts: dict[str, Context] = {}
        self.edit_log: list[dict] = []
        self.next_numbers: dict[str, int] = {}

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
        self.nodes[node.id] = node

    def remove(self, node_id: str) -> None:
        del self.nodes[node_id]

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

    def log_edit(
        self, node_id: str, action: str, source: str, before: Node | None, after: Node | None
    ) -> None:
        self.edit_log.append(
            {
                "node_id": node_id,
                "action": action,
                "source": source,
                "before": to_dict(before) if before else None,
                "after": to_dict(after) if after else None,
                "created_at": self.now(),
            }
        )
