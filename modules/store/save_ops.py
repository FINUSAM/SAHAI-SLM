"""Saving a reviewed proposal into the tree: the store's half of step 7 (save).

Shared by every store, like tree_ops. The proposal has already been checked by the validator
and reviewed by the user; only the items the user kept arrive here. Every change goes through
tree_ops, so the tree's rules still hold, and is logged with the capture's ID. The caller runs
this inside one transaction: if any item breaks a rule, nothing is saved.

What each action does (decision rules 15):
  create          a new node under parent_id, or under the new item parent_ref names
  link_existing   the existing node moves under the new parent
  duplicate_of    nothing: the item already exists
  complete        the node is done; a repeating one logs a completion and moves to next_due
  reschedule      the time fields given replace the node's own
  hand_over       the node waits on the person, with an optional follow-up; bucket waiting_for
  add_note        the note is added below the node's notes
"""

from datetime import date
from typing import Protocol

from core.tree_rules import TreeRuleError
from core.types import TIME_FIELDS, Item, NewPerson
from modules.store import tree_ops

# Fields of a create item that become fields of the new node, as they are.
NODE_FIELDS = ("type", "title", "outcome", "notes", "gtd_bucket", "context", *TIME_FIELDS,
               "repeat", "repeat_from")  # fmt: skip


class SaveRows(tree_ops.Rows, Protocol):
    """tree_ops.Rows plus what saving needs."""

    def add_person(self, name: str) -> str: ...  # returns the new person's ID
    def add_completion(self, node_id: str, completed_at: str) -> None: ...


def save(
    rows: SaveRows,
    items: list[Item],
    new_people: list[NewPerson],
    capture_id: str | None,
    next_due: dict[str, str],
) -> dict[str, str]:
    """Apply the kept items. Returns each ref (items and new people) with its stored ID.

    `next_due` gives, for each `complete` of a repeating task, its next due date (the rules
    module works it out; the store never computes a date).
    """
    ids = {p.ref: rows.add_person(p.name.strip()) for p in new_people}
    pending = list(items)
    while pending:  # an item may name a parent that comes later in the list
        ready = [i for i in pending if i.parent_ref is None or i.parent_ref in ids]
        if not ready:
            raise TreeRuleError(f"items with a missing parent: {[i.ref for i in pending]}")
        for item in ready:
            ids[item.ref] = _apply(rows, item, ids, capture_id, next_due)
        pending = [i for i in pending if i not in ready]
    for item in items:  # links between items, once every item has its ID
        if item.blocked_by_ref:
            _update(rows, ids[item.ref], {"blocked_by": _id(ids, item.blocked_by_ref)},
                    capture_id)  # fmt: skip
        if item.blocks:
            _update(rows, item.blocks, {"blocked_by": ids[item.ref]}, capture_id)
    return ids


def _apply(rows, item: Item, ids: dict, capture_id, next_due: dict) -> str:
    if item.action == "create":
        fields = {f: getattr(item, f) for f in NODE_FIELDS if getattr(item, f) is not None}
        fields["parent_id"] = item.parent_id or _id(ids, item.parent_ref)
        fields["waiting_on"] = item.waiting_on or _id(ids, item.waiting_on_ref)
        fields["blocked_by"] = item.blocked_by  # a blocked_by_ref is set once all items exist
        return tree_ops.add(rows, fields, "capture", capture_id).id
    if item.action == "duplicate_of":
        return item.existing_id
    if item.action == "link_existing":
        parent = item.parent_id or _id(ids, item.parent_ref)
        return _update(rows, item.existing_id, {"parent_id": parent}, capture_id, "move")
    if item.action == "complete":
        return _complete(rows, item, capture_id, next_due)
    if item.action == "reschedule":
        changes = {f: getattr(item, f) for f in TIME_FIELDS if getattr(item, f)}
        if not changes:
            raise TreeRuleError(f"{item.ref}: a reschedule needs a new date")
        return _update(rows, item.target_id, changes, capture_id, "reschedule")
    if item.action == "hand_over":
        person = item.waiting_on or _id(ids, item.waiting_on_ref)
        if not person:
            raise TreeRuleError(f"{item.ref}: a hand-over needs a person")
        changes = {"waiting_on": person, "gtd_bucket": "waiting_for"}
        if item.follow_up_at:
            changes["follow_up_at"] = item.follow_up_at
        return _update(rows, item.target_id, changes, capture_id, "hand_over")
    if item.action == "add_note":
        old = tree_ops.require(rows, item.target_id).notes
        note = (item.notes or "").strip()
        return _update(rows, item.target_id, {"notes": f"{old}\n{note}" if old else note},
                       capture_id, "add_note")  # fmt: skip
    raise TreeRuleError(f"{item.ref}: unknown action {item.action}")


def _complete(rows, item: Item, capture_id, next_due: dict) -> str:
    node = tree_ops.require(rows, item.target_id)
    if not node.repeat:
        return _update(rows, node.id, {"status": "done"}, capture_id, "complete")
    if item.ref not in next_due:
        raise TreeRuleError(f"{item.ref}: a repeating task needs its next date")
    changes = {"due": next_due[item.ref]}
    if node.remind_at and node.due:  # the reminder keeps its distance from the due date
        changes["remind_at"] = _shifted(node.remind_at, node.due, next_due[item.ref])
    rows.add_completion(node.id, rows.now())
    return _update(rows, node.id, changes, capture_id, "complete")


def _shifted(value: str, old_due: str, new_due: str) -> str:
    days = date.fromisoformat(new_due[:10]) - date.fromisoformat(old_due[:10])
    return (date.fromisoformat(value[:10]) + days).isoformat() + value[10:]


def _update(rows, node_id: str, changes: dict, capture_id, action: str = "update") -> str:
    return tree_ops.update(rows, node_id, changes, "capture", action, capture_id).id


def _id(ids: dict[str, str], ref: str | None) -> str | None:
    if ref is None:
        return None
    if ref not in ids:
        raise TreeRuleError(f"{ref} is not among the kept items and new people")
    return ids[ref]
