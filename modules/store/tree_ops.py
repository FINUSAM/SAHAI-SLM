"""Tree operations shared by every store implementation: add, update, drop, delete, seed.

Each store supplies a small set of row primitives (the `Rows` protocol below). The rules about
what an edit may do live here, once, so the SQLite store and the in-memory store cannot
disagree. Everything is checked before anything is written.
"""

import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import Protocol

from core.contracts import schema_errors
from core.tree_rules import TreeRuleError, make_path, node_errors
from core.types import INBOX_ID, Node, to_dict
from modules.store.interface import NotFound

ID_PREFIX = {"domain": "D", "project": "P", "stream": "S", "task": "T", "subtask": "ST"}

# Fields a caller may set. id, type, path and the timestamps are the store's own.
EDITABLE = (
    "title", "parent_id", "status", "aliases", "outcome", "notes", "gtd_bucket", "context",
    "due", "remind_at", "starts_at", "follow_up_at", "defer_until",
    "waiting_on", "blocked_by", "repeat", "repeat_from",
)  # fmt: skip
SETTABLE_ON_ADD = ("type", *EDITABLE)


class Rows(Protocol):
    """What a store must provide for the operations in this file."""

    def get(self, node_id: str) -> Node | None: ...
    def children(self, node_id: str) -> list[Node]: ...
    def all(self) -> list[Node]: ...  # in the order they were inserted
    def insert(self, node: Node) -> None: ...
    def replace(self, node: Node) -> None: ...
    def remove(self, node_id: str) -> None: ...
    def has_person(self, person_id: str) -> bool: ...
    def has_context(self, name: str) -> bool: ...
    def next_id(self, node_type: str) -> str: ...
    def now(self) -> str: ...  # UTC, ISO 8601
    def log_edit(
        self, node_id: str, action: str, source: str, before: Node | None, after: Node | None,
        capture_id: str | None = None,
    ) -> None: ...  # fmt: skip


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- reading ----------------------------------------------------------------------------------


def require(rows: Rows, node_id: str) -> Node:
    node = rows.get(node_id)
    if node is None:
        raise NotFound(node_id)
    return node


def ordered(rows: Rows) -> list[Node]:
    """Every node, each parent directly followed by its own subtree."""
    by_parent: dict[str | None, list[Node]] = {}
    for node in rows.all():
        by_parent.setdefault(node.parent_id, []).append(node)
    out: list[Node] = []

    def walk(parent_id: str | None) -> None:
        for node in by_parent.get(parent_id, []):
            out.append(node)
            walk(node.id)

    walk(None)
    return out


def first_free_number(prefix: str, ids: list[str]) -> int:
    """The number after the highest one used with this prefix: T88 and T12 give 89."""
    pattern = re.compile(rf"^{prefix}(\d+)$")
    used = [int(m.group(1)) for m in map(pattern.match, ids) if m]
    return max(used, default=0) + 1


# --- writing ----------------------------------------------------------------------------------


def ensure_inbox(rows: Rows) -> None:
    """The Inbox is one fixed row. Create it if the store does not have it yet."""
    if rows.get(INBOX_ID) is None:
        now = rows.now()
        rows.insert(
            Node(id=INBOX_ID, type="inbox", parent_id=None, title="Inbox", status="open",
                 path="Inbox", created_at=now, updated_at=now)
        )  # fmt: skip


def add(rows: Rows, fields_in: dict, source: str, capture_id: str | None = None) -> Node:
    _reject_unknown(fields_in, SETTABLE_ON_ADD)
    node_type = fields_in.get("type")
    if node_type not in ID_PREFIX:
        raise TreeRuleError(f"type must be one of {', '.join(ID_PREFIX)}")
    now = rows.now()
    values = {k: v for k, v in fields_in.items() if k != "type" and v is not None}
    node = Node(
        id=rows.next_id(node_type),
        type=node_type,
        parent_id=values.pop("parent_id", None),
        title=(values.pop("title", None) or "").strip(),
        status=values.pop("status", "open"),
        path="",
        created_at=now,
        updated_at=now,
        **values,
    )
    node = _with_path(rows, node)
    _check(rows, node)
    rows.insert(node)
    rows.log_edit(node.id, "create", source, None, node, capture_id)
    return node


def update(
    rows: Rows, node_id: str, changes: dict, source: str, action: str = "update",
    capture_id: str | None = None,
) -> Node:  # fmt: skip
    before = require(rows, node_id)
    if before.type == "inbox":
        raise TreeRuleError("the Inbox cannot be changed")
    _reject_unknown(changes, EDITABLE)
    if "title" in changes:
        changes = {**changes, "title": (changes["title"] or "").strip()}
    if "aliases" in changes and changes["aliases"] is None:
        changes = {**changes, "aliases": []}

    after = replace(before, **changes, updated_at=rows.now())
    if after.status == "done" and before.status != "done":
        if before.repeat:
            # A repeating task is never left done: done through a capture, it logs the
            # completion and moves to its next date (save_ops). Here it would stop repeating.
            raise TreeRuleError("a repeating task moves to its next date when done: say it is done")
        after.completed_at = after.updated_at
    elif after.status != "done":
        after.completed_at = None

    if after.parent_id != before.parent_id and _is_inside(rows, after.parent_id, node_id):
        raise TreeRuleError("a node cannot be moved under itself")
    after = _with_path(rows, after)
    _check(rows, after)

    moved_below = []
    if after.path != before.path or after.parent_id != before.parent_id:
        moved_below = _repathed_descendants(rows, after, rows.get(after.parent_id or ""))

    rows.replace(after)
    for child in moved_below:
        rows.replace(child)
    rows.log_edit(node_id, action, source, before, after, capture_id)
    return after


def drop(rows: Rows, node_id: str, source: str) -> Node:
    return update(rows, node_id, {"status": "dropped"}, source, action="drop")


def delete(rows: Rows, node_id: str, source: str) -> None:
    node = require(rows, node_id)
    if node.type == "inbox":
        raise TreeRuleError("the Inbox cannot be deleted")
    if rows.children(node_id):
        raise TreeRuleError("only a node with no children can be deleted; drop it instead")
    for other in rows.all():
        if other.blocked_by == node_id:
            update(rows, other.id, {"blocked_by": None}, source)
    rows.remove(node_id)
    rows.log_edit(node_id, "delete", source, node, None)


def require_empty(rows: Rows) -> None:
    if any(n.type != "inbox" for n in rows.all()):
        raise TreeRuleError("a seed tree can only be loaded into an empty store")


def load_seed_nodes(rows: Rows, seed_nodes: list[dict]) -> None:
    """Insert the nodes of a seed tree. Parents may come after their children in the file."""
    require_empty(rows)
    now = rows.now()
    waiting = [n for n in seed_nodes if n["type"] != "inbox"]
    while waiting:
        ready = [n for n in waiting if n["parent_id"] is None or rows.get(n["parent_id"])]
        if not ready:
            raise TreeRuleError(f"seed nodes with a missing parent: {[n['id'] for n in waiting]}")
        for seed in ready:
            if rows.get(seed["id"]):
                raise TreeRuleError(f"seed node {seed['id']} appears twice")
            # blocked_by may point at a node that is not loaded yet, so it is set afterwards.
            node = Node(**{k: v for k, v in seed.items() if k != "blocked_by"},
                        path="", created_at=now, updated_at=now)  # fmt: skip
            node = _with_path(rows, node)
            _check(rows, node)
            rows.insert(node)
        waiting = [n for n in waiting if n not in ready]
    for seed in seed_nodes:
        if seed.get("blocked_by"):
            node = replace(require(rows, seed["id"]), blocked_by=seed["blocked_by"])
            _check(rows, node)
            rows.replace(node)


# --- checks -----------------------------------------------------------------------------------


def _reject_unknown(given: dict, allowed: tuple[str, ...]) -> None:
    unknown = sorted(set(given) - set(allowed))
    if unknown:
        raise TreeRuleError(f"these fields cannot be set: {', '.join(unknown)}")


def _with_path(rows: Rows, node: Node) -> Node:
    parent = rows.get(node.parent_id) if node.parent_id else None
    if node.parent_id and parent is None:
        raise TreeRuleError(f"parent {node.parent_id} does not exist")
    return replace(node, path=make_path(parent.path if parent else None, node.title))


def _check(rows: Rows, node: Node) -> None:
    """Raise TreeRuleError unless `node` is valid in the tree as it stands."""
    errors = []
    if not node.title:
        errors.append("title is empty")
    parent = rows.get(node.parent_id) if node.parent_id else None
    grandparent = rows.get(parent.parent_id) if parent and parent.parent_id else None
    errors += node_errors(node, parent, grandparent)
    errors += schema_errors("node", to_dict(node))

    if node.waiting_on and not rows.has_person(node.waiting_on):
        errors.append(f"person {node.waiting_on} does not exist")
    if node.context and not rows.has_context(node.context):
        errors.append(f"context {node.context} does not exist")
    if node.blocked_by:
        if rows.get(node.blocked_by) is None:
            errors.append(f"blocked_by {node.blocked_by} does not exist")
        elif _blocker_loop(rows, node):
            errors.append("blocked_by links form a loop")
    if errors:
        raise TreeRuleError("; ".join(errors))


def _blocker_loop(rows: Rows, node: Node) -> bool:
    """True when following blocked_by from `node` comes back to it."""
    seen = {node.id}
    current = node.blocked_by
    while current:
        if current in seen:
            return True
        seen.add(current)
        blocker = rows.get(current)
        current = blocker.blocked_by if blocker else None
    return False


def _is_inside(rows: Rows, node_id: str | None, ancestor_id: str) -> bool:
    """True when `node_id` is `ancestor_id` or sits anywhere below it."""
    while node_id:
        if node_id == ancestor_id:
            return True
        node = rows.get(node_id)
        node_id = node.parent_id if node else None
    return False


def _repathed_descendants(rows: Rows, parent: Node, grandparent: Node | None) -> list[Node]:
    """Everything below `parent` with its new path, checked against its new surroundings."""
    out = []
    for child in rows.children(parent.id):
        moved = replace(child, path=make_path(parent.path, child.title))
        errors = node_errors(moved, parent, grandparent)
        if errors:
            raise TreeRuleError(f"{child.id} would break a rule: " + "; ".join(errors))
        out.append(moved)
        out += _repathed_descendants(rows, moved, parent)
    return out
